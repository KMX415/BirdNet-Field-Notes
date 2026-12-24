import {ESPLoader, Transport, md5Hex} from './vendor/esptool.js';

export class PanelError extends Error {}
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const encoder = new TextEncoder();
const hex = bytes => Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
const layout = [
  ['bootloader.bin', 0, 0x8000], ['partitions.bin', 0x8000, 4096],
  ['boot_app0.bin', 0xe000, 8192], ['firmware.bin', 0x10000, 0x640000],
];

export async function downloadFirmware(load = fetch) {
  const response = await load('./firmware/manifest.json', {cache:'no-store'});
  if (!response.ok) throw new PanelError('Firmware index unavailable. Reload the page and try again.');
  const manifest = await response.json();
  if (manifest.chip !== 'ESP32-S3' || manifest.parts.length !== layout.length)
    throw new PanelError('Unexpected firmware package. Nothing was written.');
  const files = await Promise.all(layout.map(async ([name, address, limit], i) => {
    const part = manifest.parts[i];
    if (part.file !== name || part.address !== address || !(part.size > 0 && part.size <= limit))
      throw new PanelError('Unexpected flash layout. Nothing was written.');
    const r = await load('./firmware/' + name + '?sha=' + part.sha256, {cache:'no-store'});
    if (!r.ok) throw new PanelError('Could not load ' + name + '. Nothing was written.');
    const data = new Uint8Array(await r.arrayBuffer());
    const hash = hex(new Uint8Array(await crypto.subtle.digest('SHA-256', data)));
    if (part.size !== data.length || part.sha256 !== hash)
      throw new PanelError('Firmware checksum mismatch. Reload before trying again.');
    return {address, data};
  }));
  return {version: manifest.version, files};
}

export async function identify(loader) {
  await loader.main();
  if (loader.secureDownloadMode || loader.chip.CHIP_NAME !== 'ESP32-S3')
    throw new PanelError('Expected a standard ESP32-S3. Nothing was written.');
  const features = await loader.chip.getChipFeatures(loader);
  if (await loader.detectFlashSize() !== '16MB' || !features.some(s => s.startsWith('Embedded PSRAM 8MB')))
    throw new PanelError('This installer needs 16 MB flash and 8 MB embedded PSRAM. Nothing was written.');
}

export function session(port) {
  const transport = new Transport(port, false);
  const loader = new ESPLoader({
    transport, baudrate: 460800, romBaudrate: 115200, debugLogging: false,
    terminal: { clean() {}, write() {}, writeLine() {} },
  });
  return {transport, loader};
}

export async function flash(loader, files, progress) {
  const total = files.reduce((sum, f) => sum + f.data.length, 0);
  await loader.writeFlash({
    fileArray: files, flashSize: 'keep', flashMode: 'keep', flashFreq: 'keep',
    eraseAll: false, compress: true, calculateMD5Hash: md5Hex,
    reportProgress(i, written, size) {
      const previous = files.slice(0, i).reduce((sum, f) => sum + f.data.length, 0);
      const fraction = size ? Math.min(1, written / size) : 0;
      progress(Math.min(99, Math.floor(100 * (previous + files[i].data.length * fraction) / total)), i);
    },
  });
  progress(100, files.length - 1);
}

export function settingsPacket({host, port, ssid, password}) {
  host = host.trim();
  const validHost = host.length <= 253 && host.split('.').every(label =>
    /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(label));
  const ip = host.split('.');
  if (!validHost || (/^[0-9.]+$/.test(host) && (ip.length !== 4 ||
      !ip.every(s => String(Number(s)) === s && Number(s) < 256))))
    throw new PanelError('Enter a Pi hostname or IPv4 address without http://, port or path.');
  if (!/^[0-9]{1,5}$/.test(port) || Number(port) < 1 || Number(port) > 65535)
    throw new PanelError('Choose a port from 1 to 65535.');
  const network = encoder.encode(ssid), key = encoder.encode(password);
  if (!network.length || network.length > 32 || /[\x00\r\n\t]/.test(ssid + password))
    throw new PanelError('Use a Wi-Fi name of 1–32 bytes, without tabs or line breaks.');
  if (key.length > 64 || (key.length && key.length < 8) || (key.length === 64 && !/^[a-f\d]+$/i.test(password)))
    throw new PanelError('Use an 8–63 byte Wi-Fi password, 64 hex digits, or leave blank for an open network.');
  return encoder.encode(['SETUP1', hex(encoder.encode(host)), String(Number(port)), hex(network), hex(key) || '-'].join(' ') + '\n');
}

// Keep all serial output local. Never show arbitrary device text or echo settings.
export async function configure(port, packet, status) {
  let reader, writer, timer;
  try {
    await port.open({baudRate:115200});
    reader = port.readable.getReader();
    writer = port.writable.getWriter();
    const decoder = new TextDecoder();
    let pending = '';
    async function expect(pattern, ms, error) {
      const timeout = new Promise((_, reject) => {
        timer = setTimeout(() => reject(new PanelError(error)), ms);
      });
      try {
        for (;;) {
          let idx;
          while ((idx = pending.indexOf('\n')) !== -1) {
            const line = pending.slice(0, idx).trim();
            pending = pending.slice(idx + 1);
            if (pattern.test(line)) return line;
          }
          const {value, done} = await Promise.race([reader.read(), timeout]);
          if (done) throw new PanelError('USB disconnected. Reconnect the panel and try setup again.');
          pending = (pending + decoder.decode(value, {stream:true})).slice(-4096);
        }
      } finally { clearTimeout(timer); }
    }
    status('Checking the Field Notes firmware…');
    await port.setSignals({dataTerminalReady:false, requestToSend:true});
    await sleep(150);
    await port.setSignals({requestToSend:false});
    await expect(/^BirdPanel ready \/ PSRAM /, 18000, 'No Field Notes startup detected. Check the port and install the firmware first.');
    await writer.write(encoder.encode('INFO1\n'));
    await expect(/^FIELDNOTES 1$/, 26000, 'This firmware did not confirm USB setup support. Install the current version first.');
    status('Sending settings directly over USB…');
    await writer.write(packet);
    packet.fill(0);
    const result = await expect(/^SETUP1 (OK|ERROR)$/, 26000, 'The panel did not confirm the save. Try setup again.');
    if (result !== 'SETUP1 OK') throw new PanelError('The panel rejected the settings. Check the fields and try again.');
    status('Settings saved. Waiting for the panel to join Wi-Fi…');
    await expect(/^Wi-Fi up /, 50000, 'Settings saved, but Wi-Fi is unconfirmed. Check the 2.4 GHz network and password.');
    status('Wi-Fi connected. Waiting for a picture from the Pi…');
    await expect(/^Frame 0 [1-9][0-9]* bytes$/, 90000, 'Wi-Fi connected, but no image arrived. Check the Pi address, port and station service.');
  } finally {
    packet.fill(0);
    if (reader) { await reader.cancel().catch(() => {}); reader.releaseLock(); }
    if (writer) writer.releaseLock();
    if (reader || writer) await port.close().catch(() => {});
  }
}
