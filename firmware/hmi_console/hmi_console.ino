// Control-side HMI prototype only. UNCOMPILED / UNVERIFIED ON HARDWARE.
// One ESP32, MCP23017 inputs, SSD1306 status display. NO measurement/power GPIO.
// Never connect this sketch to source/load/relay drivers or energized DUTs.
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_SSD1306.h>
#include <ArduinoJson.h>
#include <esp_system.h>

Adafruit_SSD1306 oled(128,64,&Wire,-1);
const uint8_t MCP=0x20, OLED_ADDR=0x3c;
#ifndef HMI_ENCODER_COUNT
#define HMI_ENCODER_COUNT 2
#endif
#if HMI_ENCODER_COUNT != 2 && HMI_ENCODER_COUNT != 4
#error "Choose the provisional two- or four-encoder profile"
#endif
char bootNonce[9],hostId[33]={0},rx[641];
size_t used=0;bool overflowed=false,displayOK=false,mcpOK=false,linked=false;
uint32_t sequence=0,revision=0,planRevision=0,lastFrame=0,lastState=0,lastHello=0,lastPoll=0;
bool flushDirty=false,pendingState=false;uint16_t flushAt=0;
uint32_t pendingFrame=0,pendingRevision=0,pendingPlanRevision=0;char pendingHost[33]={0};
const uint32_t HMI_LEASE_MS=1000;
struct Encoder {uint8_t a,b,button,previous=3;int accumulator=0;bool raw=true,stable=true;uint32_t changed=0;
  Encoder(uint8_t aa,uint8_t bb,uint8_t sw):a(aa),b(bb),button(sw){}
};
Encoder encoders[4]={{0,1,2},{3,4,5},{8,9,10},{11,12,13}};
const int8_t gray[16]={0,-1,1,0,1,0,0,-1,-1,0,0,1,0,1,-1,0};

bool writeMcp(uint8_t reg,uint8_t value){Wire.beginTransmission(MCP);Wire.write(reg);Wire.write(value);return Wire.endTransmission()==0;}
bool readInputs(uint16_t &value){
  Wire.beginTransmission(MCP);Wire.write(0x12);
  if(Wire.endTransmission(false)!=0)return false;
  if(Wire.requestFrom(MCP,uint8_t(2))!=2)return false;
  value=Wire.read();value|=uint16_t(Wire.read())<<8;return true;
}
void offline(const char *reason){
  linked=false;
  if(displayOK){oled.clearDisplay();oled.setTextSize(1);oled.setTextColor(SSD1306_WHITE);oled.setCursor(0,0);oled.println("Guided Probe HMI");oled.println(reason);oled.println("No control authority");oled.println("Energy UNCOMMISSIONED");flushAt=0;flushDirty=true;pendingState=false;}
}
void flushOledTick(){
  if(!displayOK||!flushDirty)return;
  if(flushAt==0){
    const uint8_t commands[]={0x00,0x20,0x00,0x21,0,127,0x22,0,7};
    Wire.beginTransmission(OLED_ADDR);Wire.write(commands,sizeof(commands));
    if(Wire.endTransmission()!=0){displayOK=false;linked=false;return;}
  }
  // At most 16 pixel bytes per loop; do not block input polling with oled.display().
  Wire.beginTransmission(OLED_ADDR);Wire.write(0x40);Wire.write(oled.getBuffer()+flushAt,16);
  if(Wire.endTransmission()!=0){displayOK=false;linked=false;return;}
  flushAt+=16;
  if(flushAt>=1024){
    flushDirty=false;
    if(pendingState){
      strncpy(hostId,pendingHost,sizeof(hostId)-1);hostId[32]=0;
      revision=pendingRevision;planRevision=pendingPlanRevision;lastFrame=pendingFrame;lastState=millis();linked=true;pendingState=false;
      Serial.print("HMI:ACK ");Serial.println(lastFrame);
    }
  }
}
void hello(){Serial.print("HMI:HELLO ");Serial.println(bootNonce);lastHello=millis();}
void event(const char *kind,int delta=0,int encoder=-1){
  if(!linked||!mcpOK||!displayOK)return;
  JsonDocument doc;doc["boot"]=bootNonce;doc["seq"]=sequence++;doc["revision"]=revision;doc["plan_revision"]=planRevision;doc["kind"]=kind;
  if(delta)doc["delta"]=delta;
  if(encoder>=0)doc["encoder"]=encoder;
  Serial.print("HMI:EVT ");serializeJson(doc,Serial);Serial.println();
}
void acceptState(const char *payload){
  if(flushDirty)return; // Keep the displayed frame coherent; the host retries snapshots.
  JsonDocument doc;
  if(deserializeJson(doc,payload))return;
  if(!doc["boot"].is<const char*>()||strcmp(doc["boot"].as<const char*>(),bootNonce)!=0)return;
  if(!doc["host"].is<const char*>()||strlen(doc["host"])>32)return;
  if(!doc["frame"].is<uint32_t>()||!doc["revision"].is<uint32_t>()||!doc["plan_revision"].is<uint32_t>())return;
  const char *host=doc["host"].as<const char*>();
  bool newHost=strcmp(host,hostId)!=0;
  if(newHost && linked && uint32_t(millis()-lastState)<=HMI_LEASE_MS)return;
  uint32_t frame=doc["frame"],rev=doc["revision"];
  if(!newHost && (frame<=lastFrame||rev<revision))return;
  if(!doc["lines"].is<JsonArray>()||doc["lines"].size()!=6)return;
  for(JsonVariant item:doc["lines"].as<JsonArray>())if(!item.is<const char*>()||strlen(item.as<const char*>())>21)return;
  if(!displayOK||!mcpOK)return;
  oled.clearDisplay();oled.setTextColor(SSD1306_WHITE);oled.setTextSize(1);
  int row=0;for(JsonVariant item:doc["lines"].as<JsonArray>()){oled.setCursor(0,row++*8);oled.print(item.as<const char*>());}
  oled.setCursor(0,56);oled.print("HMI ONLY / NO OUTPUTS");
  strncpy(pendingHost,host,sizeof(pendingHost)-1);pendingHost[32]=0;
  pendingRevision=rev;pendingPlanRevision=doc["plan_revision"].as<uint32_t>();pendingFrame=frame;pendingState=true;flushAt=0;flushDirty=true;
  // ACK means the frame was issued to the display, not optically verified pixels.
}
void execute(){
  if(strcmp(rx,"HMI:HELLO?")==0){hello();return;}
  if(strncmp(rx,"HMI:STATE ",10)==0){acceptState(rx+10);return;}
  if(strcmp(rx,"*IDN?")==0){Serial.println("GuidedProbe,HMI_ONLY,UNCOMMISSIONED,0.2");return;}
  if(strcmp(rx,"SYST:CAP?")==0){Serial.println("{\"hmi\":true,\"energy\":false,\"measure\":[]}");return;}
  Serial.println("ERROR,-221,Measurement and energy functions uncommissioned");
}
void setup(){
  Serial.begin(115200);snprintf(bootNonce,sizeof(bootNonce),"%08lX",(unsigned long)esp_random());
  Wire.begin(21,22);Wire.setClock(400000);Wire.setTimeOut(20);
  displayOK=oled.begin(SSD1306_SWITCHCAPVCC,OLED_ADDR,false,false);
  Wire.beginTransmission(OLED_ADDR);displayOK=displayOK && Wire.endTransmission()==0;
  // GPIOA0..5 used as inputs. A6/A7 are unused outputs low; no external connection.
  // GPB remains unused inputs with pullups. No expander pin controls an energy path.
  mcpOK=writeMcp(0x0a,0x00)&&writeMcp(0x14,0x00)&&writeMcp(0x15,0x00)&&writeMcp(0x00,0x3f)&&writeMcp(0x01,HMI_ENCODER_COUNT==4?0x3f:0xff)&&writeMcp(0x0c,0x3f)&&writeMcp(0x0d,HMI_ENCODER_COUNT==4?0x3f:0xff);
  uint16_t inputs;
  if(mcpOK && readInputs(inputs)){
    for(int i=0;i<HMI_ENCODER_COUNT;i++){auto &e=encoders[i];e.previous=((inputs>>e.a)&1)|(((inputs>>e.b)&1)<<1);e.raw=e.stable=((inputs>>e.button)&1);}
  }else mcpOK=false;
  offline(mcpOK?"Waiting for PC":"Encoder bus fault");hello();
}
void loop(){
  uint32_t now=millis();
  if(linked && uint32_t(now-lastState)>HMI_LEASE_MS)offline("PC link lost");
  if(!linked && uint32_t(now-lastHello)>=1000)hello();
  if(mcpOK && uint32_t(now-lastPoll)>=1){
    lastPoll=now;uint16_t inputs;
    if(!readInputs(inputs)){mcpOK=false;offline("Encoder bus fault");}
    else for(int i=0;i<HMI_ENCODER_COUNT;i++){
      auto &e=encoders[i];uint8_t next=((inputs>>e.a)&1)|(((inputs>>e.b)&1)<<1);
      if((next^e.previous)==3)e.accumulator=0;
      else e.accumulator+=gray[(e.previous<<2)|next];
      e.previous=next;
      if(e.accumulator>=4||e.accumulator<=-4){event(HMI_ENCODER_COUNT==4?"DIRECT_ADJUST":i==0?"NAV":"ADJUST",e.accumulator>0?1:-1,HMI_ENCODER_COUNT==4?i:-1);e.accumulator=0;}
      bool raw=(inputs>>e.button)&1;
      if(raw!=e.raw){e.raw=raw;e.changed=now;}
      if(raw!=e.stable && uint32_t(now-e.changed)>=25){e.stable=raw;if(!raw)event(HMI_ENCODER_COUNT==4?"DIRECT_APPLY":i==0?"FIELD_NEXT":"APPLY",0,HMI_ENCODER_COUNT==4?i:-1);}
    }
  }
  while(Serial.available()){
    char c=Serial.read();
    if(c=='\n'){if(!overflowed){rx[used]=0;execute();}used=0;overflowed=false;}
    else if(c!='\r'){if(!overflowed && used<sizeof(rx)-1 && c>=32 && c<=126)rx[used++]=c;else overflowed=true;}
  }
  flushOledTick();
}
