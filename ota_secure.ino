#include <ESP8266WiFi.h>
#include <ArduinoOTA.h>
#include <ESP8266HTTPClient.h>
#include <ESP8266httpUpdate.h>
#include <ArduinoJson.h>
#include <Hash.h>
#include <base64.h>

// ========== CONFIGURATION WIFI ==========
const char* WIFI_SSID = "Airbox-331a";      
const char* WIFI_PASSWORD = "ZDXY2bjRwEDt"; 

// ========== CONFIGURATION SERVEUR LOCAL ==========
const char* OTA_SERVER = "192.168.1.84";
const int OTA_PORT = 8000;
const char* OTA_SECRET = "MaCleSecreteOTA123!";

// ========== CONFIGURATION GITHUB ==========
const char* GITHUB_USER = "khaoullaaa";
const char* GITHUB_REPO = "esp8266_ota_system";
const char* GITHUB_BRANCH = "main";
const char* GITHUB_TOKEN = "";

// ========== HASH DU CODE ==========
// ⚠️ CETTE LIGNE EST MODIFIÉE AUTOMATIQUEMENT ⚠️
const char* CURRENT_CODE_HASH = "initial_hash";

// ========== VARIABLES GLOBALES ==========
unsigned long lastCheck = 0;
const unsigned long CHECK_INTERVAL = 30000;
unsigned long lastGitHubCheck = 0;
const unsigned long GITHUB_CHECK_INTERVAL = 300000;
bool otaInProgress = false;
String firmwareVersion = "1.0.0";

// ========== FONCTIONS UTILITAIRES ==========
String sha256(String data) {
    SHA256 sha256;
    sha256.update(data.c_str(), data.length());
    uint8_t* hash = sha256.result();
    String result = "";
    for (int i = 0; i < 32; i++) {
        if (hash[i] < 16) result += "0";
        result += String(hash[i], HEX);
    }
    return result;
}

String decodeBase64(String input) {
    String output = "";
    char* decoded = base64::decode(input);
    if (decoded) {
        output = String(decoded);
        free(decoded);
    }
    return output;
}

// ========== FONCTIONS WIFI ==========
void connectToWiFi() {
    Serial.println("\n📶 CONNEXION WIFI");
    Serial.print("SSID: ");
    Serial.println(WIFI_SSID);
    
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    
    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED && attempts < 30) {
        delay(500);
        Serial.print(".");
        digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN));
        attempts++;
    }
    
    if (WiFi.status() == WL_CONNECTED) {
        Serial.println("\n✅ WIFI CONNECTÉ");
        Serial.print("📡 IP: ");
        Serial.println(WiFi.localIP());
        digitalWrite(LED_BUILTIN, HIGH);
    } else {
        Serial.println("\n❌ ÉCHEC CONNEXION WIFI");
    }
}

// ========== FONCTIONS OTA LOCAL ==========
void checkForOTAUpdate() {
    if (otaInProgress) return;
    
    Serial.println("\n🔍 VÉRIFICATION SERVEUR LOCAL");
    
    String url = "http://" + String(OTA_SERVER) + ":" + String(OTA_PORT);
    url += "/check_code?hash=" + String(CURRENT_CODE_HASH);
    
    HTTPClient http;
    WiFiClient client;
    
    http.begin(client, url);
    http.setTimeout(10000);
    
    int httpCode = http.GET();
    
    if (httpCode == 200) {
        String response = http.getString();
        http.end();
        
        DynamicJsonDocument doc(512);
        DeserializationError error = deserializeJson(doc, response);
        
        if (!error) {
            bool codeChanged = doc["code_changed"];
            String serverHash = doc["server_hash"].as<String>();
            
            Serial.print("📋 Hash local: ");
            Serial.println(String(CURRENT_CODE_HASH).substring(0, 16) + "...");
            Serial.print("📋 Hash serveur: ");
            Serial.println(serverHash.substring(0, 16) + "...");
            
            if (codeChanged) {
                Serial.println("🚨 MISE À JOUR DISPONIBLE (LOCAL) !");
                performOTAUpdate();
            } else {
                Serial.println("✅ DÉJÀ À JOUR (LOCAL)");
            }
        } else {
            Serial.println("❌ ERREUR JSON LOCAL");
        }
    } else {
        Serial.print("❌ ERREUR HTTP LOCAL: ");
        Serial.println(httpCode);
        http.end();
    }
}

void performOTAUpdate() {
    Serial.println("\n🚀 DÉMARRAGE MISE À JOUR OTA LOCAL");
    otaInProgress = true;
    
    for (int i = 0; i < 3; i++) {
        digitalWrite(LED_BUILTIN, LOW);
        delay(200);
        digitalWrite(LED_BUILTIN, HIGH);
        delay(200);
    }
    
    String url = "http://" + String(OTA_SERVER) + ":" + String(OTA_PORT) + "/latest.json";
    
    HTTPClient http;
    WiFiClient client;
    
    http.begin(client, url);
    int httpCode = http.GET();
    
    if (httpCode == 200) {
        String response = http.getString();
        http.end();
        
        DynamicJsonDocument doc(1024);
        if (!deserializeJson(doc, response)) {
            String firmwareUrl = doc["url"].as<String>();
            String signature = doc["signature"].as<String>();
            String codeHash = doc["code_hash"].as<String>();
            
            if (sha256(codeHash + OTA_SECRET) == signature) {
                Serial.println("✅ SIGNATURE VALIDE");
                Serial.print("📥 TÉLÉCHARGEMENT: ");
                Serial.println(firmwareUrl);
                
                ESPhttpUpdate.rebootOnUpdate(true);
                t_httpUpdate_return ret = ESPhttpUpdate.update(client, firmwareUrl);
                
                if (ret == HTTP_UPDATE_OK) {
                    Serial.println("✅ MISE À JOUR RÉUSSIE");
                } else {
                    Serial.print("❌ ÉCHEC MISE À JOUR: ");
                    Serial.println(ESPhttpUpdate.getLastErrorString());
                    otaInProgress = false;
                }
            } else {
                Serial.println("❌ SIGNATURE INVALIDE");
                otaInProgress = false;
            }
        }
    } else {
        Serial.print("❌ ERREUR HTTP: ");
        Serial.println(httpCode);
        otaInProgress = false;
    }
}

// ========== FONCTIONS GITHUB ==========
void checkGitHubUpdate() {
    if (otaInProgress) return;
    
    Serial.println("\n🌐 VÉRIFICATION GITHUB");
    
    String url = "https://api.github.com/repos/";
    url += GITHUB_USER + "/" + GITHUB_REPO + "/contents/ota_secure.ino";
    url += "?ref=" + GITHUB_BRANCH;
    
    Serial.print("📡 URL GitHub: ");
    Serial.println(url);
    
    HTTPClient http;
    WiFiClient client;
    
    http.begin(client, url);
    http.addHeader("User-Agent", "ESP8266-OTA");
    http.addHeader("Accept", "application/vnd.github.v3+json");
    
    if (strlen(GITHUB_TOKEN) > 0) {
        http.addHeader("Authorization", "token " + String(GITHUB_TOKEN));
    }
    
    http.setTimeout(15000);
    int httpCode = http.GET();
    
    if (httpCode == 200) {
        String response = http.getString();
        http.end();
        
        DynamicJsonDocument doc(4096);
        DeserializationError error = deserializeJson(doc, response);
        
        if (!error) {
            if (doc.containsKey("content")) {
                String content = doc["content"].as<String>();
                String encoding = doc["encoding"].as<String>();
                
                if (encoding == "base64") {
                    String decodedContent = decodeBase64(content);
                    
                    if (decodedContent.length() > 0) {
                        String githubHash = sha256(decodedContent);
                        
                        Serial.print("📋 Hash local: ");
                        Serial.println(String(CURRENT_CODE_HASH).substring(0, 16) + "...");
                        Serial.print("📋 Hash GitHub: ");
                        Serial.println(githubHash.substring(0, 16) + "...");
                        
                        if (String(CURRENT_CODE_HASH) != githubHash) {
                            Serial.println("🚨 NOUVELLE VERSION SUR GITHUB !");
                            downloadFirmwareFromGitHub();
                        } else {
                            Serial.println("✅ DÉJÀ À JOUR AVEC GITHUB");
                        }
                    }
                }
            }
        }
    } else {
        Serial.print("❌ ERREUR GITHUB HTTP: ");
        Serial.println(httpCode);
        http.end();
    }
}

void downloadFirmwareFromGitHub() {
    Serial.println("\n📥 TÉLÉCHARGEMENT DEPUIS GITHUB");
    
    String firmwareUrl = "https://raw.githubusercontent.com/";
    firmwareUrl += GITHUB_USER + "/" + GITHUB_REPO + "/";
    firmwareUrl += GITHUB_BRANCH + "/firmware.bin";
    
    Serial.print("📦 URL firmware: ");
    Serial.println(firmwareUrl);
    
    for (int i = 0; i < 5; i++) {
        digitalWrite(LED_BUILTIN, LOW);
        delay(100);
        digitalWrite(LED_BUILTIN, HIGH);
        delay(100);
    }
    
    otaInProgress = true;
    
    ESPhttpUpdate.rebootOnUpdate(true);
    WiFiClient client;
    t_httpUpdate_return ret = ESPhttpUpdate.update(client, firmwareUrl);
    
    if (ret == HTTP_UPDATE_OK) {
        Serial.println("✅ MISE À JOUR RÉUSSIE DEPUIS GITHUB");
    } else {
        Serial.print("❌ ÉCHEC MISE À JOUR GITHUB: ");
        Serial.println(ESPhttpUpdate.getLastErrorString());
        otaInProgress = false;
    }
}

// ========== SETUP ==========
void setup() {
    Serial.begin(115200);
    delay(1000);
    
    Serial.println("\n" + String(60, '='));
    Serial.println("🚀 ESP8266 - SYSTÈME OTA AUTOMATIQUE");
    Serial.println("🌐 Version avec support GitHub");
    Serial.println(String(60, '='));
    Serial.print("📋 Version: ");
    Serial.println(firmwareVersion);
    Serial.print("📋 Hash code: ");
    Serial.println(String(CURRENT_CODE_HASH).substring(0, 16) + "...");
    
    pinMode(LED_BUILTIN, OUTPUT);
    digitalWrite(LED_BUILTIN, HIGH);
    
    connectToWiFi();
    
    ArduinoOTA.setHostname("esp8266-ota-auto");
    ArduinoOTA.begin();
    
    if (WiFi.status() == WL_CONNECTED) {
        checkForOTAUpdate();
        delay(2000);
        checkGitHubUpdate();
    }
    
    Serial.println("\n✅ SYSTÈME PRÊT");
    Serial.println("🔄 Vérification locale: 30 secondes");
    Serial.println("🌐 Vérification GitHub: 5 minutes");
    Serial.println(String(60, '='));
}

// ========== LOOP ==========
void loop() {
    ArduinoOTA.handle();
    
    static unsigned long lastBlink = 0;
    if (millis() - lastBlink > 1000 && WiFi.status() == WL_CONNECTED && !otaInProgress) {
        digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN));
        lastBlink = millis();
    }
    
    unsigned long currentMillis = millis();
    
    if (currentMillis - lastCheck > CHECK_INTERVAL) {
        if (WiFi.status() == WL_CONNECTED) {
            checkForOTAUpdate();
        } else {
            Serial.println("📡 Reconnexion WiFi...");
            connectToWiFi();
        }
        lastCheck = currentMillis;
    }
    
    if (currentMillis - lastGitHubCheck > GITHUB_CHECK_INTERVAL) {
        if (WiFi.status() == WL_CONNECTED) {
            checkGitHubUpdate();
        }
        lastGitHubCheck = currentMillis;
    }
    
    delay(100);
}