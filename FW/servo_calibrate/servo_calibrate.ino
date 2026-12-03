// Servo calibration for the switch actuator (XIAO nRF52840 + SG90).
// Open the Serial Monitor at 115200 baud, line ending "Newline", and type:
//   c        go to centre (1500 us)
//   + / -    step 10 us        ++ / --   step 50 us
//   1234     go to an exact value in us
//   d / u    go to the saved DOWN / UP end point
//   D / U    save the current position as DOWN / UP (kept until reset; note them down)
// Always move in small steps near the ends. If the servo buzzes or hums while
// standing still, it is pushing against something: back off immediately.

#include <Servo.h>

const int SERVO_PIN = D0;     // change to the pin the servo signal is wired to
const int US_MIN = 600;       // safety clamp; the real end points are well inside
const int US_MAX = 2400;

Servo servo;
int us = 1500;
int usDown = 1500, usUp = 1500;

void go(int v) {
  us = constrain(v, US_MIN, US_MAX);
  servo.writeMicroseconds(us);
  Serial.print("at ");
  Serial.print(us);
  Serial.print(" us   (down ");
  Serial.print(usDown);
  Serial.print(", up ");
  Serial.print(usUp);
  Serial.println(")");
}

void setup() {
  Serial.begin(115200);
  servo.attach(SERVO_PIN);
  delay(500);
  go(1500);
}

void loop() {
  if (!Serial.available()) return;
  String s = Serial.readStringUntil('\n');
  s.trim();
  if (s == "c") go(1500);
  else if (s == "+") go(us + 10);
  else if (s == "-") go(us - 10);
  else if (s == "++") go(us + 50);
  else if (s == "--") go(us - 50);
  else if (s == "d") go(usDown);
  else if (s == "u") go(usUp);
  else if (s == "D") { usDown = us; go(us); }
  else if (s == "U") { usUp = us; go(us); }
  else if (s.length() && isDigit(s[0])) go(s.toInt());
}
