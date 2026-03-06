#!/usr/bin/env python
import csv
import time
import datetime
import ssl
import paho.mqtt.client as mqtt
import bme680

print("""write-all.py - Displays temperature, pressure, humidity, and gas.

Press Ctrl+C to exit!

""")

try:
    sensor = bme680.BME680(bme680.I2C_ADDR_PRIMARY)
except (RuntimeError, IOError):
    sensor = bme680.BME680(bme680.I2C_ADDR_SECONDARY)

# These calibration data can safely be commented
# out, if desired.

print('Calibration data:')
for name in dir(sensor.calibration_data):

    if not name.startswith('_'):
        value = getattr(sensor.calibration_data, name)

        if isinstance(value, int):
            print('{}: {}'.format(name, value))


BROKER_HOST = '192.168.1.251'
BROKER_PORT = 8883
ca_cert_path = '/home/kitchen/Pimoroni/mqca.crt'
topic = 'bme680/kitchen'

def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        print("Connected successfully")
    else:
        print(f"Connection failed with reason {reason_code}")

def on_publish(client, userdata, mid):
    print(f"message {mid} published")
    
client = mqtt.Client()
client.on_connect = on_connect
client.on_publish = on_publish

client.tls_set(ca_certs=ca_cert_path,
    certfile='/home/kitchen/Pimoroni/ssl/client.crt',
    keyfile='/home/kitchen/Pimoroni/ssl/client.key',
    tls_version=ssl.PROTOCOL_TLSv1_2)
    
client.tls_insecure_set(True)
client.connect(BROKER_HOST, BROKER_PORT, 60)
client.loop_start()

# These oversampling settings can be tweaked to
# change the balance between accuracy and noise in
# the data.

sensor.set_humidity_oversample(bme680.OS_2X)
sensor.set_pressure_oversample(bme680.OS_4X)
sensor.set_temperature_oversample(bme680.OS_8X)
sensor.set_filter(bme680.FILTER_SIZE_3)
sensor.set_gas_status(bme680.ENABLE_GAS_MEAS)

print('\n\nInitial reading:')
for name in dir(sensor.data):
    value = getattr(sensor.data, name)

    if not name.startswith('_'):
        print('{}: {}'.format(name, value))

sensor.set_gas_heater_temperature(320)
sensor.set_gas_heater_duration(150)
sensor.select_gas_heater_profile(0)

# Up to 10 heater profiles can be configured, each
# with their own temperature and duration.
# sensor.set_gas_heater_profile(200, 150, nb_profile=1)
# sensor.select_gas_heater_profile(1)


print('\n\nPolling:')
try:
    while True:
        current_time = time.time()
        duration_seconds = 180
        start_time = time.time()
        end_time = start_time + duration_seconds
        gas_resistance = 1000000
        while time.time() < end_time:
            if sensor.data.heat_stable:
                current = sensor.data.gas_resistance
                if current < gas_resistance:
                    gas_resistance = current 
            time.sleep(2)
	
        now = datetime.datetime.now()
        if sensor.get_sensor_data():
            sensor_data = [
                now.strftime('%Y-%m-%d %H:%M:%S'),
                f"{sensor.data.temperature:.2f}",
                f"{sensor.data.pressure:.2f}",
                f"{sensor.data.humidity:.2f}"
            ]
            if gas_resistance != 1000000:
                sensor_data.append(f"{gas_resistance:.2f}")
            else:
                sensor_data.append("")
            if client.is_connected():
                result = client.publish(topic, ",".join(sensor_data))
             
            with open('sensor_data.csv', mode='a', newline='') as file:
                writer = csv.writer(file)
                writer.writerow(sensor_data)
        # Calculate time remaining to sleep to maintain interval
        offset = time.time() - current_time
        time.sleep(300 - offset)

except KeyboardInterrupt:
    client.loop_stop()
    client.disconnect()
