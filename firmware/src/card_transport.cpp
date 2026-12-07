// CardCord — Created by Ryuto.
// CardCord v4: network worker, cryptography and bounded replies.
#include "card_transport.h"
#include <ArduinoJson.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <esp_system.h>
#include <mbedtls/gcm.h>
#include <mbedtls/md.h>
bool hex(const String& s,uint8_t*out,size_t n) {
  if(s.length()!=2*n)return false;
  auto v=[](char c)->int {
    return c>='0'&&c<='9'?c-'0':c>='a'&&c<='f'?c-'a'+10:c>='A'&&c<='F'?c-'A'+10:-1;
  };
  for(size_t i=0;i<n;i++) {
    int a=v(s[2*i]),b=v(s[2*i+1]);
    if(a<0||b<0)return false;
    out[i]=(a<<4)|b;
  }return true;
}
void rpcTask(void*) {
  String lastHost;
  bool lastDemo=true,have=false;
  uint8_t reqKey[32],resKey[32],aad[26];
  uint64_t stamp=0;
  uint32_t stampAt=0;
  for(;;) {
    Job* j=nullptr;
    if(xQueueReceive(jobs,&j,portMAX_DELAY)!=pdTRUE)continue;
    Result* r=new Result {
      j->op,"", {
      }
    };
    if(j->host!=lastHost||j->demo!=lastDemo) {
      lastHost=j->host;
      lastDemo=j->demo;
      have=false;
    }
    const String base="http://"+j->host+":8771";
    auto fail=[&](const char* s) {
      r->error=s;
    };
    if(WiFi.status()!=WL_CONNECTED)fail("Wi-Fi desconectado");
    if(r->error.isEmpty()&&(!have||millis()-stampAt>60000)) {
      have=false;
      WiFiClient client;
      HTTPClient http;
      http.setConnectTimeout(1500);
      http.setTimeout(3500);
      http.useHTTP10(true);
      if(http.begin(client,base+"/device/challenge")) {
        int code=http.GET();
        JsonDocument c;
        if(code==200&&http.getSize()>0&&http.getSize()<512&&!deserializeJson(c,http.getString())) {
          const char* mode=c["mode"]|"";
          if(c["version"].as<int>()==4&&String(mode)==(j->demo?"DEMO":"DISCORD")) {
            memcpy(aad,"CARDCORD4:",10);
            const auto* md=mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
            const uint8_t* key=keys[j->demo?0:1];
            if(hex(String(c["boot"]|""),aad+10,16)&&md&&
            !mbedtls_md_hmac(md,key,32,(const uint8_t*)"cardcord-v4-request",19,reqKey)&&
            !mbedtls_md_hmac(md,key,32,(const uint8_t*)"cardcord-v4-response",20,resKey)) {
              stamp=c["time"].as<uint64_t>();
              stampAt=millis();
              have=stamp>1700000000ULL&&stamp<4102444800ULL;
            }
          }else fail("Modo/versao do servidor difere");
        }
        http.end();
      }
      if(!have&&r->error.isEmpty())fail("PC sem resposta na porta 8771");
    }
    if(r->error.isEmpty()) {
      JsonDocument d;
      deserializeJson(d,j->body);
      d["ts"]=stamp+uint32_t(millis()-stampAt)/1000;
      String body;
      serializeJson(d,body);
      if(body.length()>4000)fail("Pedido grande demais");
      else {
        std::vector<uint8_t> packet(12+body.length()+16);
        esp_fill_random(packet.data(),12);
        mbedtls_gcm_context g;
        mbedtls_gcm_init(&g);
        int err=mbedtls_gcm_setkey(&g,MBEDTLS_CIPHER_ID_AES,reqKey,256);
        if(!err)err=mbedtls_gcm_crypt_and_tag(&g,MBEDTLS_GCM_ENCRYPT,body.length(),packet.data(),12,aad,26,(const uint8_t*)body.c_str(),packet.data()+12,16,packet.data()+12+body.length());
        mbedtls_gcm_free(&g);
        if(err)fail("Falha local de criptografia");
        else {
          WiFiClient client;
          HTTPClient http;
          http.setConnectTimeout(1500);
          http.setTimeout(j->op=="open"?12000:9500);
          http.useHTTP10(true);
          if(!http.begin(client,base+"/device"))fail("Sem conexao");
          else {
            http.addHeader("Content-Type","application/octet-stream");
            int code=http.POST(packet.data(),packet.size()),size=http.getSize();
            if(code!=200||size<17||size>MAX_REPLY+16) {
              if(code==401)have=false;
              fail(code==401?"Chave/sessao invalida":"PC sem resposta; confira modo");
            }
            else {
              std::vector<uint8_t> enc(size);
              auto stream=http.getStreamPtr();
              size_t got=stream->readBytes(enc.data(),size);
              if(got!=size_t(size))fail("Resposta incompleta");
              else {
                r->data.resize(size-16);
                mbedtls_gcm_init(&g);
                err=mbedtls_gcm_setkey(&g,MBEDTLS_CIPHER_ID_AES,resKey,256);
                if(!err)err=mbedtls_gcm_auth_decrypt(&g,r->data.size(),packet.data(),12,aad,26,enc.data()+r->data.size(),16,enc.data(),r->data.data());
                mbedtls_gcm_free(&g);
                if(err) {
                  r->data.clear();
                  fail("Servidor nao autenticado");
                  have=false;
                }
              }
            }
            http.end();
          }
        }
      }
    }
    delete j;
    xQueueSend(results,&r,portMAX_DELAY);
  }
}
