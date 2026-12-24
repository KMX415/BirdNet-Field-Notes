// Node 22+. Exercise the shipped images and the real flashing library without USB.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {inflateSync} from 'node:zlib';
import {configure, downloadFirmware, flash, identify, session, settingsPacket} from '../docs/device.js';

const load = async path => new Response(await readFile(new URL(path, new URL('../docs/', import.meta.url))));
const {files} = await downloadFirmware(load);
assert.deepEqual(files.map(x => x.address), [0, 32768, 57344, 65536]);
await assert.rejects(downloadFirmware(async path => {
  const res = await load(path);
  if (!path.includes('firmware.bin')) return res;
  const data = new Uint8Array(await res.arrayBuffer());
  data[43] ^= 1;
  return new Response(data);
}), /checksum/);

const {loader} = session({getInfo: () => ({usbVendorId:0x1a86, usbProductId:0x7522})});
loader.main = async () => {};
loader.chip = {CHIP_NAME:'ESP32-S3', BOOTLOADER_FLASH_OFFSET:0, getChipFeatures:async()=>['Embedded PSRAM 8MB (AP_3v3)']};
loader.IS_STUB = true;
loader.readFlashId = async () => 0x174046;
await assert.rejects(identify(loader), /16 MB/);
loader.readFlashId = async () => 0x184046;
await identify(loader);
loader.chip.CHIP_NAME='ESP32-P4';
await assert.rejects(identify(loader), /ESP32-S3/);
loader.chip.CHIP_NAME='ESP32-S3';
let original, compressed, output, pct=0;
loader.flashDeflBegin = async (size, zsize, address) => {
  original=files.find(part=>part.address===address);
  compressed=[];
  return Math.ceil(zsize/loader.FLASH_WRITE_SIZE);
};
loader.flashDeflBlock = async data => compressed.push(data);
loader.flashDeflFinish = async () => {
  output=inflateSync(Buffer.concat(compressed));
  assert.deepEqual(output, Buffer.from(original.data));
};
loader.flashMd5sum = async () => createHash('md5').update(output).digest('hex');
await flash(loader,files, p => {assert.ok(p>=pct);pct=p;});
assert.equal(pct,100);
loader.flashMd5sum = async () => '0'.repeat(32);
await assert.rejects(flash(loader,files,()=>{}), /MD5/);

const example = {host:'station.local', port:'8787', ssid:'Test café', password:''};
for (const host of ['', 'invalid/name', '1.2.3.999', 'http://example.org', 'some host'])
  assert.throws(()=>settingsPacket({...example,host}));
assert.throws(()=>settingsPacket({...example,port:'0'}));
assert.throws(()=>settingsPacket({...example,ssid:'ü'.repeat(17)}));
const packet=settingsPacket(example);
let usb, bytesSent=0;
const send = str => usb.enqueue(new TextEncoder().encode(str));
const port = {
  open: async()=>{}, close: async()=>{}, setSignals:async()=>{},
  readable:new ReadableStream({start(c){usb=c;send('BirdPanel ready / PSRAM 8388608\r\n');}}),
  writable:new WritableStream({write(data){
    const line = new TextDecoder().decode(data);
    if (line==='INFO1\n'){send('FIELD');send('NOTES 1\n');return;}
    assert.equal(line,'SETUP1 73746174696f6e2e6c6f63616c 8787 5465737420636166c3a9 -\n');
    bytesSent=data.length;
    send('SETUP1 OK\nWi-Fi up RSSI -65\nFrame sync: waiting\nFrame 0 88888 bytes\n');
  }}),
};
await configure(port,packet,()=>{});
assert.ok(bytesSent && packet.every(b=>b===0));
console.log('Passed image integrity, chip and memory guards, verified compressed writes, corrupt readback rejection, setup and first frame.');
