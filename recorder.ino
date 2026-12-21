
// Mobile Device Motion Evidence Recorder
// ESP32-S3 + MPU6050
// Automatic recording: no external button required.
//
// Wiring:
// MPU6050 VCC -> 3V3
// MPU6050 GND -> GND
// MPU6050 SDA -> GPIO 8
// MPU6050 SCL -> GPIO 9
// AD0 -> GND
//
// LED -> GPIO 5
//
// Recording starts automatically after laptop time sync.
// Recording duration: 30 seconds.

#include <Wire.h>
#include <Preferences.h>

#define SDA_PIN 8
#define SCL_PIN 9
#define LED_PIN 5
#define MPU_ADDR 0x68

#define RATE_HZ 100
#define BLOCK_N 100
#define RECORD_SECONDS 30

const float ACC_LSB = 8192.0f;
const float GYR_LSB = 65.5f;

struct CalData {
  uint32_t magic;
  float aoff[3];
  float ascale[3];
  float gbias[3];
};

const uint32_t CAL_MAGIC = 0xCA110001;

CalData cal = {
  CAL_MAGIC,
  {0, 0, 0},
  {1, 1, 1},
  {0, 0, 0}
};

bool calLoaded = false;
Preferences prefs;

bool recording = false;
bool sessionStarted = false;

uint32_t n = 0;
uint32_t rows = 0;
uint32_t blockNo = 0;

uint32_t startUs = 0;
uint32_t nextUs = 0;

uint32_t syncEpoch = 0;
uint32_t syncMs = 0;

String prevHash = "";
String blockText = "";

// ----------------------------------------------------------------
// SHA-256
// ----------------------------------------------------------------

uint32_t shaH[8];
uint8_t shaBuf[64];
uint32_t shaBufLen;
uint64_t shaTotal;

const uint32_t SHA_K[64] = {
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,
  0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
  0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,
  0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
  0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,
  0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,
  0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
  0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,
  0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
  0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,
  0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,
  0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
  0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,
  0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
};

uint32_t rotr32(uint32_t x, uint32_t n) {
  return (x >> n) | (x << (32 - n));
}

void shaBlock(const uint8_t *p) {
  uint32_t w[64];

  for (int i = 0; i < 16; i++) {
    w[i] =
      ((uint32_t)p[4*i] << 24) |
      ((uint32_t)p[4*i+1] << 16) |
      ((uint32_t)p[4*i+2] << 8) |
      p[4*i+3];
  }

  for (int i = 16; i < 64; i++) {
    uint32_t s0 =
      rotr32(w[i-15], 7) ^
      rotr32(w[i-15], 18) ^
      (w[i-15] >> 3);

    uint32_t s1 =
      rotr32(w[i-2], 17) ^
      rotr32(w[i-2], 19) ^
      (w[i-2] >> 10);

    w[i] = w[i-16] + s0 + w[i-7] + s1;
  }

  uint32_t a=shaH[0], b=shaH[1], c=shaH[2], d=shaH[3];
  uint32_t e=shaH[4], f=shaH[5], g=shaH[6], h=shaH[7];

  for (int i = 0; i < 64; i++) {
    uint32_t S1 =
      rotr32(e,6) ^ rotr32(e,11) ^ rotr32(e,25);

    uint32_t ch = (e & f) ^ (~e & g);
    uint32_t t1 = h + S1 + ch + SHA_K[i] + w[i];

    uint32_t S0 =
      rotr32(a,2) ^ rotr32(a,13) ^ rotr32(a,22);

    uint32_t mj = (a & b) ^ (a & c) ^ (b & c);
    uint32_t t2 = S0 + mj;

    h=g; g=f; f=e; e=d+t1;
    d=c; c=b; b=a; a=t1+t2;
  }

  shaH[0]+=a; shaH[1]+=b; shaH[2]+=c; shaH[3]+=d;
  shaH[4]+=e; shaH[5]+=f; shaH[6]+=g; shaH[7]+=h;
}

void shaInit() {
  const uint32_t H0[8] = {
    0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,
    0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19
  };

  for (int i = 0; i < 8; i++) shaH[i] = H0[i];

  shaBufLen = 0;
  shaTotal = 0;
}

void shaUpdate(const uint8_t *d, size_t n) {
  shaTotal += n;

  while (n--) {
    shaBuf[shaBufLen++] = *d++;

    if (shaBufLen == 64) {
      shaBlock(shaBuf);
      shaBufLen = 0;
    }
  }
}

void shaFinal(uint8_t *out) {
  uint64_t bits = shaTotal * 8;

  uint8_t pad = 0x80;
  uint8_t zero = 0;
  uint8_t len[8];

  shaUpdate(&pad, 1);

  while (shaBufLen != 56) {
    shaUpdate(&zero, 1);
  }

  for (int i = 0; i < 8; i++) {
    len[i] = (uint8_t)(bits >> (56 - 8*i));
  }

  shaUpdate(len, 8);

  for (int i = 0; i < 8; i++) {
    out[4*i]   = shaH[i] >> 24;
    out[4*i+1] = shaH[i] >> 16;
    out[4*i+2] = shaH[i] >> 8;
    out[4*i+3] = shaH[i];
  }
}

String sha256Hex(const String &s) {
  shaInit();

  shaUpdate((const uint8_t *)s.c_str(), s.length());

  uint8_t out[32];
  shaFinal(out);

  String hex;
  char b[3];

  for (int i = 0; i < 32; i++) {
    sprintf(b, "%02x", out[i]);
    hex += b;
  }

  return hex;
}

// ----------------------------------------------------------------
// MPU6050
// ----------------------------------------------------------------

void writeReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(val);
  Wire.endTransmission();
}

void initMPU() {
  writeReg(0x6B, 0x80);
  delay(100);

  writeReg(0x6B, 0x01);
  writeReg(0x1C, 0x08);
  writeReg(0x1B, 0x08);
  writeReg(0x1A, 0x03);
  writeReg(0x19, 0x04);

  delay(100);
}

bool readMPU(float v[6]) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);

  if (Wire.endTransmission(false) != 0) return false;

  if (Wire.requestFrom((uint8_t)MPU_ADDR, (uint8_t)14) != 14) {
    return false;
  }

  int16_t r[7];

  for (int i = 0; i < 7; i++) {
    int hi = Wire.read();
    int lo = Wire.read();
    r[i] = (int16_t)((hi << 8) | lo);
  }

  for (int i = 0; i < 3; i++) {
    v[i] = (r[i] / ACC_LSB - cal.aoff[i]) * cal.ascale[i];
    v[3+i] = r[4+i] / GYR_LSB - cal.gbias[i];
  }

  return true;
}

void loadCal() {
  CalData tmp;

  prefs.begin("mpucal", true);
  size_t got = prefs.getBytes("cal", &tmp, sizeof(tmp));
  prefs.end();

  if (got == sizeof(tmp) && tmp.magic == CAL_MAGIC) {
    cal = tmp;
    calLoaded = true;
  }
}

// ----------------------------------------------------------------
// Recording
// ----------------------------------------------------------------

void startSession() {
  uint32_t epoch =
    syncEpoch ? syncEpoch + (millis() - syncMs) / 1000 : 0;

  char hdr[640];

  snprintf(hdr, sizeof(hdr),
    "#device,ESP32S3-MOTION-01\n"
    "#fw,2.0\n"
    "#sensor,MPU6050,+-4g,+-500dps\n"
    "#rate_hz,%d\n"
    "#cal_status,%s\n"
    "#cal,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.4f,%.4f,%.4f\n"
    "#start_epoch,%lu\n"
    "#time_source,laptop clock sent by logger\n"
    "#cols,sample_no,t_ms,ax,ay,az,gx,gy,gz\n",

    RATE_HZ,
    calLoaded ? "stored" : "NONE (raw values)",
    cal.aoff[0], cal.aoff[1], cal.aoff[2],
    cal.ascale[0], cal.ascale[1], cal.ascale[2],
    cal.gbias[0], cal.gbias[1], cal.gbias[2],
    (unsigned long)epoch
  );

  Serial.print(hdr);

  prevHash = sha256Hex(String(hdr));
  blockText = "";

  n = 0;
  rows = 0;
  blockNo = 0;

  startUs = micros();
  nextUs = startUs;

  recording = true;
  sessionStarted = true;

  Serial.println("!Recording started automatically");
}

void flushBlock() {
  if (blockText.length() == 0) return;

  prevHash = sha256Hex(prevHash + blockText);

  blockNo++;

  Serial.printf(
    "H,%lu,%s\n",
    (unsigned long)blockNo,
    prevHash.c_str()
  );

  blockText = "";
}

void stopSession() {
  flushBlock();

  Serial.printf(
    "#end,%lu,%s\n",
    (unsigned long)rows,
    prevHash.c_str()
  );

  recording = false;
  digitalWrite(LED_PIN, LOW);

  Serial.println("!Recording completed");
}

void sampleOnce() {
  float v[6];

  uint32_t idx = n++;

  if (!readMPU(v)) return;

  char line[96];

  uint32_t tms = (micros() - startUs) / 1000;

  snprintf(line, sizeof(line),
    "%lu,%lu,%.4f,%.4f,%.4f,%.3f,%.3f,%.3f\n",
    (unsigned long)idx,
    (unsigned long)tms,
    v[0], v[1], v[2],
    v[3], v[4], v[5]
  );

  Serial.print(line);

  blockText += line;
  rows++;

  if (rows % BLOCK_N == 0) {
    flushBlock();
  }
}

// ----------------------------------------------------------------
// Setup
// ----------------------------------------------------------------

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);

  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);

  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(400000);

  delay(1500);

  initMPU();
  loadCal();

  Serial.println(
    calLoaded
      ? "!READY calibration loaded"
      : "!READY WARNING no stored calibration"
  );

  for (int i = 0; i < (calLoaded ? 2 : 6); i++) {
    digitalWrite(LED_PIN, HIGH);
    delay(120);
    digitalWrite(LED_PIN, LOW);
    delay(120);
  }
}

// ----------------------------------------------------------------
// Main loop
// ----------------------------------------------------------------

void loop() {

  // Receive laptop time synchronization.
  while (Serial.available()) {
    String s = Serial.readStringUntil('\n');

    if (s.length() > 1 && s[0] == 'T') {
      syncEpoch = strtoul(s.c_str() + 1, NULL, 10);
      syncMs = millis();
    }
  }

  // Start automatically after receiving laptop time.
  if (!sessionStarted && syncEpoch != 0) {
    startSession();
  }

  // Record at 100 Hz.
  if (recording) {

    digitalWrite(LED_PIN, HIGH);

    if ((uint32_t)(millis() - (startUs / 1000)) >=
        RECORD_SECONDS * 1000UL) {
      stopSession();
      return;
    }

    if ((int32_t)(micros() - nextUs) >= 0) {
      nextUs += 1000000UL / RATE_HZ;
      sampleOnce();
    }
  }
}
