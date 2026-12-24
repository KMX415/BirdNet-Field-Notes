#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <LovyanGFX.hpp>
#include <esp_lcd_panel_rgb.h>
#include <esp_lcd_panel_ops.h>
#if __has_include("station.h")
#include "station.h"
#else
#include "station.example.h"
#endif

static const String frameEndpoint = String("http://") + BIRDPANEL_HOST + ":" + BIRDPANEL_PORT + "/frame/";
lgfx::LGFX_Sprite lcd;
extern "C" { extern volatile uint32_t field_frames,field_resyncs,field_last_blocks; }
esp_lcd_panel_handle_t display=nullptr;
void startDisplay(){
 esp_lcd_rgb_panel_config_t c={};
 c.clk_src=LCD_CLK_SRC_DEFAULT;
 c.data_width=16;
 c.num_fbs=1;
 c.bounce_buffer_size_px=800*10;  // 48 transfers/frame, each fits in half of the 32 KiB cache
 c.flags.fb_in_psram=true;
 c.dma_burst_size=64;
 c.hsync_gpio_num=40;c.vsync_gpio_num=41;c.de_gpio_num=42;c.pclk_gpio_num=39;c.disp_gpio_num=-1;
 // LGFX sprites store high byte first. Route its two bytes to the corresponding RGB lanes.
 const int pins[16]={21,47,48,45,38,9,10,11,12,13,14,7,17,18,3,46};
 for(int i=0;i<16;i++)c.data_gpio_nums[i]=pins[i^8];
 auto &t=c.timings;
 t.h_res=800;t.v_res=480;t.pclk_hz=16000000;
 t.hsync_pulse_width=t.vsync_pulse_width=4;
 t.hsync_front_porch=t.vsync_front_porch=t.hsync_back_porch=t.vsync_back_porch=8;
 t.flags.hsync_idle_low=t.flags.vsync_idle_low=1;
 t.flags.pclk_active_neg=1;
 ESP_ERROR_CHECK(esp_lcd_new_rgb_panel(&c,&display));
 ESP_ERROR_CHECK(esp_lcd_panel_reset(display));
 ESP_ERROR_CHECK(esp_lcd_panel_init(display));
 void *pixels=nullptr;
 ESP_ERROR_CHECK(esp_lcd_rgb_panel_get_frame_buffer(display,1,&pixels));
 lcd.setBuffer(pixels,800,480,16);
 Serial.println("BirdPanel ready: buffered RGB 16 MHz");
}
bool readTouch(uint16_t *x,uint16_t *y){
 static bool pressed=false;
 static uint16_t lastX=0,lastY=0;
 Wire.beginTransmission(0x5D);Wire.write(0x81);Wire.write(0x4e);
 if(Wire.endTransmission(false)!=0 || Wire.requestFrom((uint8_t)0x5D,(size_t)6)!=6)return false;
 uint8_t report[6];Wire.readBytes(report,6);
 if(report[0]&128){
  pressed=(report[0]&15)>0;
  if(pressed){lastX=report[2]|(report[3]<<8);lastY=report[4]|(report[5]<<8);}
  Wire.beginTransmission(0x5d);Wire.write(0x81);Wire.write(0x4e);Wire.write(0);Wire.endTransmission();
 }
 *x=lastX;*y=lastY;return pressed;
}
Preferences prefs;
String ssid, password, tag;
uint8_t *frame;
uint8_t *fastFrame=nullptr;
constexpr size_t fastSize=120*1024;
int page=0;
uint32_t due=0, until=0;
bool down=false, online=false;
bool wifiUp=false, touchReady=false;
uint8_t failures=0;
uint32_t lastReport=0, lastReconnect=0;
uint32_t lastSuccess=0,lastRoam=0;
int nextAP=0;
// Multiple access points can share this SSID. Try another when the Pi is unreachable.
void tryNextAP(){
 String current=WiFi.BSSIDstr();
 int count=WiFi.scanNetworks(false,false,false,180);
 for(int i=0;i<count;i++){
  int n=(i+nextAP)%count;
  if(WiFi.SSID(n)!=ssid || WiFi.BSSIDstr(n)==current || WiFi.RSSI(n)<-85)continue;
  uint8_t mac[6];memcpy(mac,WiFi.BSSID(n),6);
  int ch=WiFi.channel(n);
  Serial.printf("Wi-Fi candidate RSSI %d\n",WiFi.RSSI(n));
  nextAP=n+1;
  WiFi.disconnect();delay(150);
  WiFi.begin(ssid.c_str(),password.c_str(),ch,mac);
  break;
 }
 WiFi.scanDelete();lastRoam=millis();lastReconnect=millis();
}
void command(uint8_t b){Wire.beginTransmission(0x30);Wire.write(b);Wire.endTransmission();}
void status(const char* msg){
 lcd.fillScreen(0x0924); lcd.setTextColor(0xBFCF);lcd.setTextSize(3);
 lcd.drawString("BIRDNET  /  FIELD NOTES",36,170);
 lcd.setTextSize(2);lcd.drawString(msg,36,242);
}
void setup(){
 Serial.begin(115200);Wire.begin(15,16);delay(150);
 for(int i=0;i<8;i++){
  Wire.beginTransmission(0x5d);if(!Wire.endTransmission()){touchReady=true;break;}
  command(250);pinMode(1,OUTPUT);digitalWrite(1,LOW);delay(120);pinMode(1,INPUT);delay(100);
 }
 command(16);delay(50);command(0);Wire.setClock(400000);
 startDisplay();frame=(uint8_t*)ps_malloc(256000);
 prefs.begin("birdpanel",false);ssid=prefs.getString("ssid");password=prefs.getString("pw");
 WiFi.mode(WIFI_STA);WiFi.setSleep(false);WiFi.setAutoReconnect(true);
 uint8_t ap[6];
 if(ssid.length()){
  if(prefs.getBytesLength("goodAP")==6 && prefs.getBytes("goodAP",ap,6)==6)
   WiFi.begin(ssid.c_str(),password.c_str(),0,ap);
  else WiFi.begin(ssid.c_str(),password.c_str());
 }
 status(ssid.length()?"Connecting to Wi-Fi...":"Waiting for USB Wi-Fi setup");
 Serial.printf("BirdPanel ready / PSRAM %u / touch %s / buffer %s / saved %d\n",ESP.getPsramSize(),touchReady?"GT911":"missing",frame?"ok":"failed",ssid.length()>0);
}
bool refresh(){
 if(!frame||WiFi.status()!=WL_CONNECTED)return false;
 HTTPClient h;h.setConnectTimeout(1800);h.setTimeout(15000);
 h.begin(frameEndpoint + page);
 const char* keys[]={"ETag"};h.collectHeaders(keys,1);
 if(tag.length())h.addHeader("If-None-Match",tag);
 int code=h.GET(), n=h.getSize();bool ok=code==304;
 if(code==200 && n>100 && n<256000){
  constexpr auto caps=MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT;
  if(!fastFrame && heap_caps_get_free_size(caps)>fastSize+80*1024 && heap_caps_get_largest_free_block(caps)>=fastSize)
   fastFrame=(uint8_t*)heap_caps_malloc(fastSize,caps);
  uint8_t *jpg=(fastFrame && size_t(n)<=fastSize)?fastFrame:frame;
  ok=h.getStream().readBytes(jpg,n)==size_t(n) && lcd.drawJpg(jpg,n,0,0);
  if(ok){tag=h.header("ETag");Serial.printf("Frame %d %d bytes\n",page,n);}
 }
 if(!ok) Serial.printf("Frame failed HTTP %d size %d\n",code,n);
 if(ok && code==304 && millis()-lastReport>30000){lastReport=millis();Serial.println("Station 304 unchanged");}
 h.end();return ok;
}
void loop(){
 static uint32_t reported=0;
 if(millis()-reported>=5000){
  reported=millis();
  Serial.printf("Frame sync: %lu scans %lu recoveries %lu blocks\n",(unsigned long)field_frames,(unsigned long)field_resyncs,(unsigned long)field_last_blocks);
 }
 if(Serial.available()){
  String s=Serial.readStringUntil('\n');int i=s.indexOf('\t');
  if(s.endsWith("\r"))s.remove(s.length()-1);
  if(s.startsWith("JOIN ")&&i>5&&i<=37&&s.length()-i-1<=64){
   prefs.putString("ssid",s.substring(5,i));prefs.putString("pw",s.substring(i+1));
   if(prefs.getString("ssid")==s.substring(5,i)&&prefs.getString("pw")==s.substring(i+1)){
    Serial.println("Wi-Fi saved");Serial.flush();ESP.restart();
   }else Serial.println("Wi-Fi save failed");
  }
 }
 bool connected=WiFi.status()==WL_CONNECTED;
 if(connected!=wifiUp){
  wifiUp=connected;due=0;
  if(connected)Serial.printf("Wi-Fi up RSSI %d channel %d\n",WiFi.RSSI(),WiFi.channel());
  else Serial.println("Wi-Fi lost");
 }
 if(!connected && ssid.length() && millis()-lastReconnect>20000){lastReconnect=millis();WiFi.begin(ssid.c_str(),password.c_str());}
 uint16_t x,y;bool touch=readTouch(&x,&y);
 if(touch&&!down){
  Serial.printf("Touch %d %d\n",x,y);
  page=(x>=495&&y>=105&&y<425)?1+(y-105)/80:0;
  until=millis()+20000;due=0;tag="";
 }
 down=touch;
 if(page && int32_t(millis()-until)>=0){page=0;due=0;tag="";}
 if(!due||int32_t(millis()-due)>=0){
  bool ok=refresh();
  if(ok){
   if(!online && WiFi.BSSID()){
    uint8_t ap[6]={};
    if(prefs.getBytesLength("goodAP")!=6 || prefs.getBytes("goodAP",ap,6)!=6 || memcmp(ap,WiFi.BSSID(),6))
     prefs.putBytes("goodAP",WiFi.BSSID(),6);
   }
   failures=0;online=true;lastSuccess=millis();
  }
  else if(ssid.length() && failures<2 && ++failures==2){
   status(connected?"Station offline  /  Retrying...":"Reconnecting to Wi-Fi...");tag="";online=false;
  }
  due=millis()+(ok?2200:4000);
  if(!ok && connected && failures>=2 && millis()-lastSuccess>18000 && millis()-lastRoam>20000)tryNextAP();
 }
 delay(18);
}
