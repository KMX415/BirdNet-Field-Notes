import {PanelError, session, identify, flash, downloadFirmware, settingsPacket, configure} from './device.js';

const $ = id => document.getElementById(id);
let board, bundle, selectedPort, writing = false;
const supported = !!navigator.serial && window.isSecureContext && window.top === window.self;
function status(text, error = false) {
  $('status').textContent = text;
  $('status').classList.toggle('error', error);
}
function busy(value) {
  for (const name of ['connect','cancel','save','confirm','host','port','ssid','password'])
    $(name).disabled = value;
  $('write').disabled = value || !$('confirm').checked;
  $('flashTab').disabled = $('setupTab').disabled = value || !!board;
}
function tab(setup) {
  $('flashTab').setAttribute('aria-pressed', String(!setup));
  $('setupTab').setAttribute('aria-pressed', String(setup));
  $('setup').hidden = !setup;
  $('install').hidden = setup;
  $('progress').hidden = true;
  $('password').value = '';
  status('');
}
function connected(value) {
  $('confirm').checked = false;
  $('confirmRow').hidden = $('write').hidden = $('cancel').hidden = !value;
  $('connect').hidden = value;
  $('board').textContent = value ? 'Detected ESP32-S3 · 16 MB flash · 8 MB PSRAM' :
    'Elecrow Advance 7″ · 16 MB flash · 8 MB PSRAM';
}
function showError(error, fallback) {
  if (error.name === 'NotFoundError') status('No port selected. Choose your panel to continue.');
  else if (error instanceof PanelError) status(error.message, true);
  else status(fallback, true);
}
async function release() {
  if (!board) return;
  const old = board;
  board = null;
  try { if (old.loader.chip) await old.loader.after('hard_reset', false); } catch { /* RESET is also available on the board. */ }
  try { await old.transport.disconnect(); } catch { /* A disconnected cable closes the port. */ }
  connected(false);
}
$('unsupported').hidden = supported;
if (!supported) {
  document.querySelector('.tabs').hidden = true;
} else {
  tab(false);
  $('flashTab').onclick = () => tab(false);
  $('setupTab').onclick = () => tab(true);
  $('confirm').onchange = () => { $('write').disabled = !$('confirm').checked; };
  $('connect').onclick = async () => {
    busy(true);
    $('progress').hidden = true;
    selectedPort = null;
    try {
      selectedPort = await navigator.serial.requestPort();
      status('Downloading and checking all four firmware files…');
      bundle = await downloadFirmware();
      $('version').textContent = 'Firmware ' + bundle.version;
      status('Reading chip and memory information…');
      board = session(selectedPort);
      await identify(board.loader);
      connected(true);
      status('Ready for version ' + bundle.version + '. USB can identify the chip, but only you can confirm the screen model.');
    } catch (e) {
      await release();
      selectedPort = null;
      showError(e, 'Could not prepare the display. Close serial monitors, check the USB cable and retry. See Connection help below.');
    } finally { busy(false); }
  };
  $('cancel').onclick = async () => {
    busy(true);
    await release();
    selectedPort = null;
    status('Disconnected. Nothing was written.');
    busy(false);
  };
  $('write').onclick = async () => {
    if (!board || !$('confirm').checked || writing) return;
    busy(true);
    writing = true;
    $('progress').value = 0;
    $('progress').hidden = false;
    try {
      await flash(board.loader, bundle.files, (pct, i) => {
        $('progress').value = pct;
        status('Writing and verifying part ' + (i + 1) + ' of 4 · ' + pct + '% — keep USB connected.');
      });
      await release();
      tab(true);
      status('Firmware verified. Keep USB connected to set up Wi-Fi and the Pi. If the panel stays in download mode, tap RESET.');
    } catch {
      await release();
      selectedPort = null;
      status('Flash or verification failed. Reconnect the display and retry the full install before unplugging it.', true);
    } finally { writing = false; busy(false); }
  };
  $('save').onclick = async () => {
    let packet;
    try {
      packet = settingsPacket({host:$('host').value, port:$('port').value, ssid:$('ssid').value, password:$('password').value});
      busy(true);
      if (!selectedPort) selectedPort = await navigator.serial.requestPort();
      $('password').value = '';
      await configure(selectedPort, packet, status);
      status('Connected. Your panel received a picture from BirdNET. You can now move it to USB power.');
    } catch (e) {
      showError(e, 'Unable to finish USB setup. Check the cable, close any serial monitor and try again.');
    } finally {
      packet?.fill(0);
      selectedPort = null;
      busy(false);
    }
  };
  window.addEventListener('beforeunload', e => {
    if (writing) { e.preventDefault(); e.returnValue = ''; }
  });
}
