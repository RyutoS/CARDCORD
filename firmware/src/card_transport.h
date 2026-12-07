// CardCord — Created by Ryuto.
#pragma once
#include <Arduino.h>
#include <vector>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
constexpr int MAX_REPLY=32768;
extern uint8_t keys[2][32];
extern QueueHandle_t jobs,results;
struct Job {
  String op,body,host;
  bool demo;
};
struct Result {
  String op,error;
  std::vector<uint8_t> data;
};
bool hex(const String& s,uint8_t*out,size_t n);
void rpcTask(void*);
