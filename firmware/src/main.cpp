// CardCord — Created by Ryuto.
#include <Arduino.h>
#include <M5Cardputer.h>
#include <ArduinoJson.h>
#include <WiFi.h>
#include <Preferences.h>
#include <SPI.h>
#include <SD.h>
#include <vector>
#include <algorithm>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/task.h>
#include "card_transport.h"
constexpr int W=240,H=135, COLS=38;
constexpr uint16_t CC_BG=0x0842, CC_PANEL=0x1124, CC_GREEN=0x7F2B, CC_TEXT=0xDEFB, CC_MUTED=0x84D0, CC_WARN=0xFCA0, CC_SEL=0x2349;
auto &lcd=M5Cardputer.Display;
Preferences prefs;
struct Link {
  String path,label;
};
struct Message {
  String id,author,preview;
  int files;
};
struct Attachment {
  String id,name;
};
std::vector<Link> links;
std::vector<Message> messages;
std::vector<Attachment> files;
std::vector<String> lines;
std::vector<uint8_t> image;
String ssid,password,host,room,title,note,draft,detailId,pendingOp;
bool silentPoll=false;
uint32_t lastHash=0;
bool demo=true,keyReady=false,pending=false,online=false,following=true,screenOff=false,dim=false;
uint8_t keys[2][32];
int selected=0,roomSelected=0,detailOffset=0,attachmentSelected=0,field=0;
uint32_t lastPoll=0,lastActivity=0,connectingAt=0;
enum View {
  SETTINGS,CONNECTING,TIMELINE,ROOMS,DETAIL,FILES,PICTURE,COMPOSE,HELP
};
View view=SETTINGS,returnView=TIMELINE;
// Preserve the originating screen when opening an attachment.
View pictureReturn=DETAIL,filesReturn=DETAIL;
bool detailForImages=false;
bool homeView() {
  return room=="/channels/@me"||room=="/channels/@me/";
}
QueueHandle_t jobs,results;
// Text layout and local settings.
String clip(const String& s,int n) {
  return s.length()<=unsigned(n)?s:s.substring(0,n-3)+"...";
}
String tail(const String& s,int n) {
  return s.length()<=unsigned(n)?s:s.substring(s.length()-n);
}
void text(const String& s,int x,int y,uint16_t fg=CC_TEXT,uint16_t bg=CC_BG) {
  lcd.setTextColor(fg,bg);
  lcd.drawString(s,x,y);
}
int idx(int i,int size) {
  return size?std::max(0,std::min(i,size-1)):0;
}
void wrap(const String& s) {
  String line;
  for(unsigned i=0;i<s.length();i++) {
    char c=s[i];
    if(c=='\n') {
      lines.push_back(line);
      line="";
      continue;
    }
    if(line.length()>=COLS) {
      int b=line.lastIndexOf(' ');
      if(b>15) {
        lines.push_back(line.substring(0,b));
        line=line.substring(b+1);
      }else {
        lines.push_back(line);
        line="";
      }
    }
    line+=c;
  }
  lines.push_back(line);
}
bool loadKeys() {
  SPI.begin(40,39,14,12);
  if(!SD.begin(12,SPI,10000000))return false;
  File f=SD.open("/CARDCORD.KEY",FILE_READ);
  JsonDocument d;
  bool ok=false;
  if(f&&f.size()<512&&!deserializeJson(d,f)) {
    ok=d["version"].as<int>()==4&&hex(String(d["demo"]|""),keys[0],32)&&hex(String(d["discord"]|""),keys[1],32);
  }
  if(f)f.close();
  SD.end();
  return ok;
}
bool privateIP(const String& s) {
  IPAddress a;
  if(!a.fromString(s))return false;
  return a[0]==10||(a[0]==192&&a[1]==168)||(a[0]==172&&a[1]>=16&&a[1]<=31)||(a[0]==100&&a[1]>=64&&a[1]<=127);
}
// LCD views.
void header(const String& heading) {
  lcd.fillRect(0,0,W,16,CC_PANEL);
  text(clip(heading,29),4,4,CC_GREEN,CC_PANEL);
  text(demo?"DEMO":"LIVE",210,4,demo?CC_WARN:CC_GREEN,CC_PANEL);
}
void footer(const String& s) {
  lcd.fillRect(0,109,W,26,CC_PANEL);
  text(clip(pending&&!silentPoll?"Aguardando servidor...":note,38),4,112,pending&&!silentPoll?CC_MUTED:CC_WARN,CC_PANEL);
  text(clip(s,38),4,124,CC_MUTED,CC_PANEL);
}
void render() {
  if(screenOff)return;
  lcd.startWrite();
  lcd.fillScreen(CC_BG);
  header(view==SETTINGS?"CARDCORD / CONFIG":view==ROOMS?(homeView()?"AMIGOS / CONVERSAS":"CARDCORD / CONVERSAS"):view==HELP?"CARDCORD / TECLAS":title.isEmpty()?"CARDCORD 0.6":title);
  if(!keyReady) {
    text("CARDCORD.KEY ausente ou invalida",4,37,CC_WARN);
    text("Copie para a raiz do microSD.",4,53);
    text("Reinicie o Cardputer.",4,69);
    footer("Nao digite nem compartilhe a chave.");
    lcd.endWrite();
    return;
  }
  if(view==SETTINGS) {
    String vals[4]= {
      ssid,"",host,demo?"DEMO (teste)":"DISCORD (real)"
    };
    for(unsigned i=0;i<password.length();i++)vals[1]+='*';
    const char* labels[]= {
      "Wi-Fi","Senha","IP PC","Modo"
    };
    for(int i=0;i<4;i++) {
      int y=22+i*20;
      if(i==field)lcd.fillRect(0,y-2,W,18,CC_SEL);
      text(String(i==field?"> ":"  ")+labels[i]+": "+tail(vals[i],25),3,y,i==field?CC_GREEN:CC_TEXT,i==field?CC_SEL:CC_BG);
    }
    footer(field==3?"ESPACO muda | ENTER conecta":"TAB campo | ENTER avanca");
  }else if(view==CONNECTING) {
    text("Conectando Wi-Fi 2.4 GHz...",4,40,CC_GREEN);
    text("FN+ESC cancela",4,58);
    footer("Aguarde alguns segundos.");
  }else if(view==ROOMS) {
    int start=std::max(0,roomSelected-6);
    for(int i=start;i<int(links.size())&&i<start+7;i++) {
      int y=20+(i-start)*12;
      if(i==roomSelected)lcd.fillRect(0,y-1,W,12,CC_SEL);
      text(String(i==roomSelected?"> ":"  ")+clip(links[i].label,35),4,y,i==roomSelected?CC_GREEN:CC_TEXT,i==roomSelected?CC_SEL:CC_BG);
    }
    if(links.empty())text("Abra uma conversa no PC.",4,40,CC_MUTED);
    footer(homeView()?"[+] online [~] ausente [-] DND [*]":"J/K navega | ENTER abre");
  }else if(view==TIMELINE) {
    selected=idx(selected,messages.size());
    int start=std::max(0,selected-3);
    for(int i=start;i<int(messages.size())&&i<start+4;i++) {
      int y=20+(i-start)*22;
      bool chosen=i==selected;
      uint16_t bg=chosen?CC_SEL:CC_BG;
      if(chosen)lcd.fillRect(0,y-2,W,22,CC_SEL);
      const auto&m=messages[i];
      text(String(chosen?"> ":"  ")+clip(m.author,m.files?28:35)+(m.files?" [IMG]":""),3,y,CC_GREEN,bg);
      text(clip(m.preview.isEmpty()?"[anexo]":m.preview,37),12,y+10,CC_TEXT,bg);
    }
    if(messages.empty())text("Nenhuma mensagem visivel.",4,40,CC_MUTED);
    footer(!messages.empty()&&messages[selected].files?"TAB chats | I imagem | ENTER le":"TAB chats | N escreve | ENTER le");
  }else if(view==DETAIL) {
    int end=std::min(int(lines.size()),detailOffset+7);
    for(int i=detailOffset;i<end;i++)text(lines[i],4,21+(i-detailOffset)*12,i==0?CC_GREEN:CC_TEXT);
    footer(files.empty()?"J/K rola | ESC volta":"I abre imagem | J/K rola | ESC");
  }else if(view==FILES) {
    int start=std::max(0,attachmentSelected-6);
    for(int i=start;i<int(files.size());i++) {
      int y=20+(i-start)*12;
      bool chosen=i==attachmentSelected;
      uint16_t bg=chosen?CC_SEL:CC_BG;
      if(chosen)lcd.fillRect(0,y-1,W,12,bg);
      text(String(chosen?"> ":"  ")+clip(files[i].name,34),4,y,chosen?CC_GREEN:CC_TEXT,bg);
    }
    footer("ENTER abre | FN+ESC volta");
  }else if(view==PICTURE) {
    if(!image.empty())lcd.drawJpg(image.data(),image.size(),0,0);
    else text("Imagem indisponivel",4,40,CC_WARN);
    // Full, centered JPEG from the server. FN+ESC returns to the originating view.
  }else if(view==COMPOSE) {
    text("Mensagem (ENTER envia):",4,22,CC_GREEN);
    String b=tail(draft,222)+"_";
    for(int i=0;i<6;i++) {
      unsigned st=i*COLS;
      if(st>=b.length())break;
      text(b.substring(st,st+COLS),4,36+i*11);
    }
    footer("FN+ESC cancela | DEL apaga");
  }else if(view==HELP) {
    const char* help[]= {
      "TAB - conversas / mensagens","J/K ou FN setas - navegar","N ou FN+2 - escrever","ENTER le | I abre imagem","FN+3 antigas | FN+4 recentes","FN+5 atualiza | FN+6 config","FN+7 tela off | FN+ESC volta"
    };
    for(int i=0;i<7;i++)text(help[i],4,20+12*i,i==0?CC_GREEN:CC_TEXT);
    footer("Pressione FN+ESC para voltar.");
  }
  lcd.endWrite();
}
// RPC dispatcher on the UI thread.
bool request(const String& op,JsonDocument& doc,bool silent=false) {
  if(pending||WiFi.status()!=WL_CONNECTED) {
    note=pending?"Pedido em andamento":"Wi-Fi desconectado";
    render();
    return false;
  }
  doc["op"]=op;
  doc["room"]=room;
  Job* j=new Job {
    op,"",host,demo
  };
  serializeJson(doc,j->body);
  if(xQueueSend(jobs,&j,0)!=pdTRUE) {
    delete j;
    note="Fila ocupada";
    render();
    return false;
  }
  pending=true;
  pendingOp=op;
  silentPoll=silent;
  lastPoll=millis();
  if(!silent)render();
  return true;
}
bool request(const String& op,bool silent=false) {
  JsonDocument d;
  return request(op,d,silent);
}
// Attachment navigation: one image opens directly; multiple show a picker.
bool requestImage(const String& messageId,const String& fileId,View back) {
  JsonDocument d;
  d["id"]=messageId;
  if(!fileId.isEmpty())d["file"]=fileId;
  pictureReturn=back;
  return request("image",d);
}
void openPictures(View origin) {
  if(files.empty()) {
    note="Sem imagens nesta mensagem";
    render();
    return;
  }
  if(files.size()==1) {
    requestImage(detailId,files[0].id,origin);
    return;
  }
  filesReturn=origin;
  attachmentSelected=0;
  view=FILES;
  render();
}
// Snapshot reconciliation and response handling.
bool idLess(const Message&a,const Message&b) {
  return a.id.length()!=b.id.length()?a.id.length()<b.id.length():a.id<b.id;
}
void snapshot(JsonDocument& d,const String& op) {
  String next=d["room"]|"",anchor=messages.empty()?"":messages[idx(selected,messages.size())].id;
  bool switched=next!=room,reset=switched||op=="bottom"||op=="send"||op=="open";
  int added=0;
  if(reset) {
    messages.clear();
    draft="";
    following=true;
  }
  room=next;
  title=String(d["title"]|"");
  String roomAnchor=links.empty()?"":links[idx(roomSelected,links.size())].path;
  links.clear();
  for(JsonObject c:d["links"].as<JsonArray>()) {
    links.push_back( {
      String(c["p"]|""),String(c["n"]|"")
    });
  }
  roomSelected=idx(roomSelected,links.size());
  for(int i=0;i<int(links.size());i++)if(links[i].path==roomAnchor)roomSelected=i;
  for(JsonObject m:d["messages"].as<JsonArray>()) {
    Message item {
      String(m["i"]|""),String(m["a"]|""),String(m["t"]|""),m["f"]|0
    };
    auto at=std::find_if(messages.begin(),messages.end(),[&](const Message&x) {
      return x.id==item.id;
    });
    if(at==messages.end()) {
      messages.push_back(item);
      added++;
    }else *at=item;
  }
  std::sort(messages.begin(),messages.end(),idLess);
  if(messages.size()>120) {
    if(op=="older")messages.resize(120);
    else messages.erase(messages.begin(),messages.end()-120);
  }
  if(op=="older")following=false;
  if(reset||following)selected=idx(messages.size()-1,messages.size());
  else for(int i=0;i<int(messages.size());i++)if(messages[i].id==anchor) {
    selected=i;
    break;
  }
  selected=idx(selected,messages.size());
  if(homeView()) {
    if(op=="open"||switched) {
      roomSelected=idx((d["friends_count"]|0)>0?1:0,links.size());
    }
    if(view==TIMELINE||view==ROOMS||op=="open")view=ROOMS;
  }else if(op=="open"||op=="send")view=TIMELINE;
  note=op=="older"?(added?"Historico carregado":"Sem mais nesta rolagem"):String(d["note"]|"Conectado");
}
void handleResult() {
  Result*r=nullptr;
  if(xQueueReceive(results,&r,0)!=pdTRUE)return;
  bool wasSilent=silentPoll;
  bool showImages=r->op=="detail"&&detailForImages;
  detailForImages=false;
  pending=false;
  silentPoll=false;
  pendingOp="";
  lastPoll=millis();
  if(!r->error.isEmpty()||r->data.empty()) {
    online=false;
    note=r->error.isEmpty()?"Resposta vazia":r->error;
    if(r->op=="send")note="Envio incerto. Confira antes.";
  }else if(r->data[0]==1) {
    online=true;
    note="";
    for(size_t i=1;i<r->data.size();i++)note+=char(r->data[i]);
    if(r->op=="send")note="Envio incerto. Confira antes.";
  }else if(r->data[0]==2&&r->op=="image") {
    image.assign(r->data.begin()+1,r->data.end());
    view=PICTURE;
    online=true;
    note="";
  }else if(r->data[0]==0) {
    uint32_t hash=2166136261u;
    for(uint8_t b:r->data) {
      hash^=b;
      hash*=16777619u;
    }
    if(wasSilent&&online&&hash==lastHash) {
      delete r;
      return;
    }
    if(r->op=="state")lastHash=hash;
    else lastHash=0;
    JsonDocument d;
    if(deserializeJson(d,r->data.data()+1,r->data.size()-1))note="JSON invalido";
    else if(r->op=="detail") {
      online=true;
      lines.clear();
      files.clear();
      detailOffset=0;
      attachmentSelected=0;
      wrap(String(d["a"]|"Autor")+" "+String(d["time"]|"").substring(11,16));
      if(!d["reply"].isNull()) {
        wrap("> "+String(d["reply"]["a"]|""));
        wrap(String(d["reply"]["t"]|""));
        wrap("----------------");
      }
      wrap(String(d["t"]|""));
      for(JsonObject f:d["files"].as<JsonArray>()) {
        files.push_back( {
          String(f["i"]|""),String(f["n"]|"")
        });
      }
      if(!files.empty())wrap(String("[")+files.size()+" imagem(ns) - I abre]");
      view=DETAIL;
      note="";
      if(showImages) {
        view=TIMELINE;
        openPictures(TIMELINE);
      }
    }else {
      online=true;
      snapshot(d,r->op);
    }
  }else note="Resposta invalida";
  delete r;
  render();
}
// Keyboard, Wi-Fi and main loop.
void configure() {
  WiFi.disconnect(false,false);
  view=SETTINGS;
  field=0;
  online=false;
  room="";
  title="";
  lastHash=0;
  messages.clear();
  links.clear();
  lines.clear();
  files.clear();
  draft="";
  note="";
  render();
}
void connectWifi() {
  if(!keyReady||ssid.isEmpty()||!privateIP(host)) {
    note="Informe Wi-Fi e IP local valido";
    render();
    return;
  }
  prefs.putString("ssid",ssid);
  prefs.putString("pwd",password);
  prefs.putString("host",host);
  prefs.putBool("demo",demo);
  WiFi.mode(WIFI_STA);
  WiFi.persistent(false);
  WiFi.setAutoReconnect(true);
  WiFi.setSleep(true);
  WiFi.begin(ssid.c_str(),password.c_str());
  view=CONNECTING;
  connectingAt=millis();
  note="";
  render();
}
void input() {
  auto& kb=M5Cardputer.Keyboard;
  static uint64_t previous=0;
  uint64_t held=0;
  for(const auto& k:kb.keyList()) {
    if(k.x>=0&&k.x<14&&k.y>=0&&k.y<4)held|=1ULL<<(k.y*14+k.x);
  }
  uint64_t pressed=held&~previous;
  previous=held;
  if(!pressed)return;
  lastActivity=millis();
  if(screenOff||dim) {
    screenOff=false;
    dim=false;
    lcd.setBrightness(100);
    render();
    return;
  }
  auto fresh=[&](int x,int y) {
    return (pressed&(1ULL<<(y*14+x)))!=0;
  };
  const auto&s=kb.keysState();
  String typed;
  if(!s.fn&&!s.ctrl&&!s.alt) {
    for(const auto& k:kb.keyList())if(k.x>=0&&k.x<14&&k.y>=0&&k.y<4&&fresh(k.x,k.y)) {
      // HID special-key codes can be printable ASCII: skip their physical positions.
      if((k.y==0&&k.x==13)||(k.y==1&&k.x==0)||(k.y==2&&(k.x==0||k.x==1||k.x==13))||(k.y==3&&k.x<=2))continue;
      const auto val=kb.getKeyValue(k);
      char c=(s.shift||kb.capslocked())?val.value_second:val.value_first;
      if(c>=32&&c<=126)typed+=c;
    }
  }
  bool esc=s.esc&&fresh(0,0),up=s.up&&fresh(11,2),down=s.down&&fresh(11,3);
  bool enter=s.enter&&fresh(13,2),tab=s.tab&&fresh(0,1),del=(s.del||s.backspace)&&fresh(13,0);
  if(!keyReady)return;
  if(view==CONNECTING) {
    if(esc)configure();
    return;
  }
  if(view==SETTINGS) {
    if(tab) {
      field=(field+1)%4;
      render();
      return;
    }
    if(enter) {
      if(field<3) {
        field++;
        render();
      }else connectWifi();
      return;
    }
    if(esc) {
      field=(field+3)%4;
      render();
      return;
    }
    if(field==3) {
      if((s.left&&fresh(10,3))||(s.right&&fresh(12,3))||typed.length())demo=!demo;
      render();
      return;
    }
    String* v=field==0?&ssid:field==1?&password:&host;
    unsigned lim=field==0?32:field==1?63:15;
    if(del&&v->length())v->remove(v->length()-1);
    for(unsigned i=0;i<typed.length()&&v->length()<lim;i++)*v+=typed[i];
    note="";
    render();
    return;
  }
  if(s.f7&&fresh(7,0)) {
    screenOff=true;
    lcd.setBrightness(0);
    return;
  }
  if(pending&&pendingOp!="state")return;
  if(esc) {
    if(view==PICTURE) {
      image.clear();
      view=pictureReturn;
    }
    else if(view==FILES)view=filesReturn;
    else if(view==HELP)view=returnView;
    else if(view==COMPOSE) {
      draft="";
      view=TIMELINE;
    }
    else if(view==DETAIL||view==ROOMS) {
      if(homeView()) {
        view=ROOMS;
      }else view=TIMELINE;
    }
    else {
      returnView=view;
      view=HELP;
    }
    note="";
    render();
    return;
  }
  if(view==COMPOSE) {
    if(s.f5&&fresh(5,0)) {
      request("state");
      return;
    }
    if(enter) {
      draft.trim();
      if(!online) {
        note="Atualize antes de enviar";
        render();
        return;
      }if(!draft.isEmpty()) {
        JsonDocument d;
        d["text"]=draft;
        request("send",d);
      }return;
    }
    if(del&&draft.length())draft.remove(draft.length()-1);
    for(unsigned i=0;i<typed.length()&&draft.length()<600;i++)draft+=typed[i];
    render();
    return;
  }
  if(view==PICTURE||view==HELP)return;
  if(s.f6&&fresh(6,0)) {
    if(pending) {
      note="Aguarde a atualizacao";
      render();
    }else configure();
    return;
  }
  if((s.f1&&fresh(1,0))||tab) {
    view=view==ROOMS&&!homeView()?TIMELINE:ROOMS;
    render();
    return;
  }
  if(s.f5&&fresh(5,0)) {
    request("state");
    return;
  }
  if(!homeView()&&((s.f3&&fresh(3,0))||(s.f4&&fresh(4,0)))) {
    view=TIMELINE;
    request(s.f3?"older":"bottom");
    return;
  }
  bool j=typed.indexOf('j')>=0,k=typed.indexOf('k')>=0;
  up=up||k;
  down=down||j;
  if(view==TIMELINE) {
    if((s.f2&&fresh(2,0))||typed.indexOf('n')>=0) {
      if(!room.isEmpty()&&!homeView()) {
        view=COMPOSE;
        note="";
        render();
      }return;
    }
    if(up||down) {
      if(up&&selected==0) {
        request("older");
        return;
      }
      if(down&&selected==int(messages.size())-1&&!following) {
        request("bottom");
        return;
      }
      selected=idx(selected+(down?1:-1),messages.size());
      following=following&&selected==int(messages.size())-1;
      render();
    }else if(!messages.empty()&&(enter||typed.indexOf('i')>=0)) {
      const auto& m=messages[selected];
      detailId=m.id;
      // I opens the single image with one RPC; ENTER reads text as before.
      bool wantsImage=typed.indexOf('i')>=0||(enter&&m.preview.isEmpty()&&m.files);
      if(wantsImage&&m.files==1) {
        requestImage(m.id,"",TIMELINE);
        return;
      }
      if(wantsImage&&!m.files) {
        note="Sem imagens nesta mensagem";
        render();
        return;
      }
      JsonDocument d;
      d["id"]=detailId;
      if(request("detail",d))detailForImages=wantsImage;
    }else if(typed.indexOf('h')>=0) {
      returnView=view;
      view=HELP;
      render();
    }
  }else if(view==ROOMS) {
    if(up||down) {
      roomSelected=idx(roomSelected+(down?1:-1),links.size());
      render();
    }
    else if(enter&&!links.empty()) {
      JsonDocument d;
      d["path"]=links[roomSelected].path;
      request("open",d);
    }
  }else if(view==DETAIL) {
    if(up||down) {
      detailOffset=idx(detailOffset+(down?1:-1),std::max(1,int(lines.size())-6));
      render();
    }
    else if((typed.indexOf('i')>=0||enter)&&!files.empty()) {
      openPictures(DETAIL);
    }
  }else if(view==FILES) {
    if(up||down) {
      attachmentSelected=idx(attachmentSelected+(down?1:-1),files.size());
      render();
    }
    else if(enter&&!files.empty()) {
      requestImage(detailId,files[attachmentSelected].id,FILES);
    }
  }
}
void setup() {
  auto cfg=M5.config();
  cfg.internal_mic=false;
  cfg.internal_spk=false;
  cfg.internal_imu=false;
  cfg.internal_rtc=false;
  cfg.external_display_value=0;
  M5Cardputer.begin(cfg,true);
  if(lcd.width()<lcd.height())lcd.setRotation(1);
  lcd.setFont(&fonts::Font0);
  lcd.setTextSize(1);
  lcd.setBrightness(100);
  keyReady=loadKeys();
  prefs.begin("cardcord04",false);
  ssid=prefs.getString("ssid","");
  password=prefs.getString("pwd","");
  host=prefs.getString("host","");
  demo=prefs.getBool("demo",true);
  jobs=xQueueCreate(1,sizeof(Job*));
  results=xQueueCreate(1,sizeof(Result*));
  if(!jobs||!results||xTaskCreate(rpcTask,"card-rpc",12288,nullptr,1,nullptr)!=pdPASS) {
    note="Sem memoria para rede";
    keyReady=false;
  }
  lastActivity=millis();
  render();
  if(keyReady&&!ssid.isEmpty()&&privateIP(host))connectWifi();
}
void loop() {
  M5Cardputer.update();
  input();
  handleResult();
  if(view==CONNECTING) {
    if(WiFi.status()==WL_CONNECTED) {
      view=TIMELINE;
      note="";
      render();
      request("state");
    }
    else if(millis()-connectingAt>20000) {
      configure();
      note="Falha Wi-Fi";
      render();
    }
  }
  if(!screenOff&&!dim&&millis()-lastActivity>45000) {
    dim=true;
    lcd.setBrightness(18);
  }
  if(((view==TIMELINE&&following)||(view==ROOMS&&homeView()))&&!pending&&!screenOff&&millis()-lastPoll>(dim?15000:(homeView()?8000:5000))&&WiFi.status()==WL_CONNECTED)request("state",true);
  delay(12);
}
