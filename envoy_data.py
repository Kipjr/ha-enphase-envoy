#!/usr/bin/python3
# 
# Reads telemetry from an Enphase Envoy and writes JSON records to stdout.
#
# Version 1.0 1st September 2021 - Initial release
# Version 1.1 7th November 2021 - Include date/time to output for checking 
# Version 1.2 6th April 2022 - tidy up some comments
# Version 1.3 7th April 2022 - converted to work as a Home Assistant Addon
# 
#Version 1.4 17th July 2023 - converted to work with V7 firmware by https://github.com/helderfmf
#
# Ian Mills
# vk2him@gmail.com
#


import json
import urllib3
import requests
from requests.auth import HTTPDigestAuth
import threading
import pprint
from datetime import datetime
import time
import xml.etree.ElementTree as ET
#disable warnings of self signed certificate https
urllib3.disable_warnings()
 
pp = pprint.PrettyPrinter()
import xml.etree.ElementTree as ET
import hashlib
import os
import sys
session = requests.Session()


# Settings come from environment variables, then data/options.json (optional).
options_file = os.environ.get("OPTIONS_FILE", "data/options.json")
if os.path.exists(options_file):
    with open(options_file, "r") as f:
        option_dict = json.load(f)
else:
    option_dict = {}


def get_option(key, default=None):
    return os.environ.get(key, option_dict.get(key, default))


def get_bool_option(key, default=False):
    value = get_option(key, default)
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() == "true"

def get_float_option(key, default):
    value = get_option(key, default)
    try:
        return float(value)
    except (TypeError, ValueError):
        print(f'Invalid value for {key}: using default {default}')
        return float(default)
##

class _Timestamp:
    """Formats the current time on every use.

    This used to be a plain string built once at import, so every log line
    carried the time the add-on started instead of when the event happened.
    """

    def __str__(self):
        return datetime.now().strftime("%d/%m/%Y %H:%M:%S")


dt_string = _Timestamp()
#print ("date =", dt_string)

#
##### Settings Start here
#
# I use the Home Assistant Mosquito broker add-on but you can use an external one if needed
# python

ENVOY_HOST = get_option("ENVOY_HOST", "envoy.local")  # ** Enter envoy-s IP. Note - use FQDN and not envoy.local if issues connecting
ENVOY_USE_HTTPS= get_bool_option("ENVOY_USE_HTTPS")
ENVOY_USER= get_option("ENVOY_USER")
ENVOY_USER_PASS= get_option("ENVOY_USER_PASS")
BATTERY_INSTALLED= get_bool_option("BATTERY_INSTALLED")
DEBUG= get_bool_option("DEBUG")
RETRY_DELAY = get_float_option("RETRY_DELAY", 0)
####  End Settings - no changes after this line

#Password generator
userName = b'installer'
DEFAULT_REALM = b'enphaseenergy.com'
gSerialNumber = None
tokenfile = 'data/token.txt'
####  End Settings - no changes after this line

#json validator
def is_json_valid(json_data):
    if isinstance(json_data, bytes):
        json_data = json_data.decode('utf-8', errors='replace')
    try:
        json.loads(json_data)
    except ValueError as e:
        return False
    return True

# Get info
ENVOY_SCHEME = None  # resolved by fetch_envoy_info(): 'http' or 'https'


def fetch_envoy_info(host, use_https, attempts=12, wait=5, timeout=5):
    """Fetch /info from the Envoy, retrying and auto-detecting the scheme.

    A single failed connection must not kill the add-on: straight after a Home
    Assistant restart the network path to the Envoy may not be up yet. Firmware
    D8.3.5286 and later also dropped the plain HTTP endpoints, so a wrong
    ENVOY_USE_HTTPS setting must not be fatal either - the other scheme is
    tried and, if it works, logged as the value to set.
    """
    preferred = 'https' if use_https else 'http'
    fallback = 'http' if use_https else 'https'
    for attempt in range(1, attempts + 1):
        for scheme in (preferred, fallback):
            url = '%s://%s/info' % (scheme, host)
            try:
                response = session.get(url, timeout=timeout, verify=False)
            except requests.exceptions.RequestException as err:
                print(dt_string, 'Cannot reach Envoy at', url,
                      '(attempt %d of %d): %s' % (attempt, attempts, err))
                continue
            if response.status_code != 200:
                print(dt_string, 'Envoy /info returned', response.status_code, 'from', url)
                continue
            if scheme != preferred:
                print(dt_string, 'Envoy only answers on', scheme, '- set ENVOY_USE_HTTPS to',
                      'true' if scheme == 'https' else 'false', 'to skip this probe')
            return response, url, scheme
        if attempt < attempts:
            time.sleep(wait)
    return None, None, None


response_info, url_info, ENVOY_SCHEME = fetch_envoy_info(ENVOY_HOST, ENVOY_USE_HTTPS)
if response_info is None:
    print(dt_string, 'Giving up on the Envoy - check ENVOY_HOST, that it is powered on,'
          ' and whether it requires ENVOY_USE_HTTPS')
    sys.exit(1)
print(dt_string, 'Using', ENVOY_SCHEME, 'for the Envoy at', ENVOY_HOST)

serialNumber = []
version = []
try:
    root = ET.fromstring(response_info.content)
    serialNumber = [child.text for child in root.iter('sn')]
    version = [child.text for child in root.iter('software')]
except ET.ParseError as err:
    print(dt_string, 'Cannot decode /info from', url_info, ':', err)

if len(serialNumber) != 0:
    serialNumber = serialNumber[0]
    print(dt_string,'Serial number:', serialNumber)
else:
    print (dt_string,'Cannot decode serial number did not got valid XML for <sn> from ', url_info)
    print (dt_string,'Response content:', response_info.content)
    sys.exit(1)

envoy_version = None
if len(version) != 0:
    if version[0].count('D7.') == 1:
        print (dt_string,'Detected FW version 7')
        envoy_version=7
    elif version[0].count('D8.') == 1:
        print (dt_string,'Detected Firmware version D8')
        envoy_version=8
    elif version[0].count('R5.') == 1:
        print (dt_string,'Detected Firmware version R5')
        envoy_version=5
    elif version[0].count('D5.') == 1:
        print (dt_string,'Detected Firmware version D5')
        envoy_version=5
    else:
        print (dt_string,'Cannot match firmware version, got ', version)
else:
    print (dt_string,'Cannot decode firmware version, did not got valid XML for <software> from ', url_info)
    print (dt_string,'Response content:', response_info.content)

if envoy_version is None:
    print (dt_string,'Cannot determine the Envoy firmware version, will not start')
    sys.exit(1)

if envoy_version != 5 and (not ENVOY_USER or not ENVOY_USER_PASS):
    print (dt_string,'Firmware', envoy_version, 'needs ENVOY_USER and ENVOY_USER_PASS to generate a token')
    sys.exit(1)

#Token generator
def token_gen(token):
    if token is None or token=='':
        print(dt_string,'Generating new token')
        data = {'user[email]': ENVOY_USER, 'user[password]': ENVOY_USER_PASS}
        if DEBUG: print(dt_string, 'Token data:', data)
        response = requests.post('https://enlighten.enphaseenergy.com/login/login.json?', data=data)
        if response.status_code != 200:
            print(dt_string,'Failed connect to https://enlighten.enphaseenergy.com/login/login.json? to generate token part 1 got', response, ' using this info', data )
        else:
            if DEBUG: print(dt_string, 'Token response', response.text)
            response_data = json.loads(response.text)
            data = {'session_id': response_data['session_id'], 'serial_num': serialNumber, 'username': ENVOY_USER}
            response = requests.post('https://entrez.enphaseenergy.com/tokens', json=data)
            if response.status_code != 200:
                print(dt_string,'Failed connect to https://entrez.enphaseenergy.com/tokens to generate token part 2 got', response, ' using this info', data )
            else:
                print(dt_string,'Token generated', response.text)
                with open(tokenfile, 'w') as f:
                    f.write(response.text)
                return response.text
    else:
        return token

#cache token
if envoy_version != 5:
    if not os.path.exists(tokenfile):
        with open(tokenfile, 'w') as f:
            f.write('')

    with open(tokenfile, 'r') as f:
        try:
            ENVOY_TOKEN = f.read()
            if ENVOY_TOKEN:
                print (dt_string, 'Read token from file',tokenfile,': ',ENVOY_TOKEN)
                pass
            else:
                print (dt_string, 'No token in file:', tokenfile)
                ENVOY_TOKEN=token_gen(None)
                pass
        except Exception as e:
            print(e)

## Generation of Envoy password based on serial number, copy from https://github.com/sarnau/EnphaseEnergy/passwordCalc.py
## Credits to Markus Fritze https://github.com/sarnau/EnphaseEnergy
def emupwGetPasswdForSn(serialNumber, userName, realm):
    if serialNumber == None or userName == None:
        return None
    if realm == None:
        realm = DEFAULT_REALM
    return hashlib.md5(b'[e]' + userName + b'@' + realm + b'#' + serialNumber + b' EnPhAsE eNeRgY ').hexdigest()

def emupwGetPasswd(userName,realm):
    global gSerialNumber
    if gSerialNumber:
        return emupwGetPasswdForSn(gSerialNumber, userName, realm);
    return None;

def emupwGetPublicPasswd(serialNumber, userName, realm, expiryTimestamp=0):
    if expiryTimestamp==0:
        expiryTimestamp = int(time.time());
    return hashlib.md5(userName + b'@' + realm + b'#' + serialNumber + b'%d' % expiryTimestamp).hexdigest()

def emupwGetMobilePasswd(serialNumber,userName,realm=None):
    global gSerialNumber
    gSerialNumber = serialNumber
    digest = emupwGetPasswdForSn(serialNumber,userName,realm)
    countZero = digest.count('0')
    countOne = digest.count('1')
    password = ''
    for cc in digest[::-1][:8]:
        if countZero == 3 or countZero == 6 or countZero == 9:
            countZero = countZero -1
        if countZero > 20:
            countZero = 20
        if countZero < 0:
            countZero = 0
        if countOne == 9 or countOne == 15:
            countOne = countOne -1
        if countOne > 26:
            countOne = 26
        if countOne < 0:
            countOne = 0
        if cc == '0':
            password += chr(ord('f') + countZero)
            countZero = countZero - 1
        elif cc == '1':
            password += chr(ord('@') + countOne)
            countOne = countOne -1
        else:
            password += cc
    return password

def scrape_stream_production():
    poll_interval = get_float_option("POLL_INTERVAL", 1)
    global ENVOY_TOKEN
    ENVOY_TOKEN=token_gen(ENVOY_TOKEN)
    while True:
        delay = max(RETRY_DELAY, 1)  # floor the error retry at 1s; poll_interval on success
        try:
            url = '%s://%s/production.json' % (ENVOY_SCHEME, ENVOY_HOST)
            headers = {"Authorization": "Bearer " + ENVOY_TOKEN}
            stream = session.get(url, timeout=5, verify=False, headers=headers)
            if stream.status_code == 401:
                print(dt_string,'Failed to autenticate', stream, ' generating new token')
                ENVOY_TOKEN=token_gen(None)
                headers = {"Authorization": "Bearer " + ENVOY_TOKEN}
                stream = session.get(url, timeout=5, verify=False, headers=headers)
            elif stream.status_code != 200:
                print(dt_string,'Failed connect to Envoy got ', stream)
            else:
                if is_json_valid(stream.content):
                    #print(dt_string, 'Json Response:', stream.json())
                    json_string = json.dumps(stream.json())
                    print(json_string)
                    print(dt_string, 'Invalid Json Response:', stream.content)
        except requests.exceptions.RequestException as e:
            print(dt_string, ' Exception fetching stream data: %s' % e)
        time.sleep(delay)

def scrape_stream_livedata():
    poll_interval = get_float_option("POLL_INTERVAL", 0.6)
    global ENVOY_TOKEN
    ENVOY_TOKEN=token_gen(ENVOY_TOKEN)
    activate_json={"enable": 1}
    while True:
        delay = max(RETRY_DELAY, 1)  # floor the error retry at 1s; poll_interval on success
        try:
            url = 'https://%s/ivp/livedata/status' % ENVOY_HOST 
            headers = {"Authorization": "Bearer " + ENVOY_TOKEN}
            stream = session.get(url, timeout=5, verify=False, headers=headers)
            if stream.status_code == 401:
                print(dt_string,'Failed to autenticate', stream, ' generating new token')
                ENVOY_TOKEN=token_gen(None)
                headers = {"Authorization": "Bearer " + ENVOY_TOKEN}
                stream = session.get(url, timeout=5, verify=False, headers=headers)
            elif stream.status_code != 200:
                print(dt_string,'Failed connect to Envoy got ', stream)
            elif is_json_valid(stream.content):
                if stream.json()['connection']['sc_stream'] == 'disabled':
                    url_activate='https://%s/ivp/livedata/stream' % ENVOY_HOST
                    print(dt_string, 'Stream is not active, trying to enable')
                    response_activate=session.post(url_activate, verify=False, headers=headers, json=activate_json)
                    if is_json_valid(response_activate.content):
                        if response_activate.json()['sc_stream']=='enabled':
                            print(dt_string, 'Success, stream is active now')
                            delay = poll_interval  # not an error, give the Envoy a moment for fresh data
                        else:
                            print(dt_string, 'Failed to activate stream ', response_activate.content)
                    else:
                        print(dt_string, 'Invalid Json Response:', response_activate.content)
                else:
                    json_string = json.dumps(stream.json())
                    #print(dt_string, 'Json Response:', json_string)
                    print(json_string)
                print(dt_string, 'Invalid Json Response:', stream.content)

        except requests.exceptions.RequestException as e:
            print(dt_string, ' Exception fetching stream data: %s' % e)
        time.sleep(delay)

def scrape_stream_meters():
    poll_interval = get_float_option("POLL_INTERVAL", 0.6)
    global ENVOY_TOKEN
    ENVOY_TOKEN=token_gen(ENVOY_TOKEN)
    while True:
        delay = max(RETRY_DELAY, 1)  # floor the error retry at 1s; poll_interval on success
        try:
            url = 'https://%s/ivp/meters/readings' % ENVOY_HOST
            if DEBUG: print(dt_string, 'Url:', url)
            headers = {"Authorization": "Bearer " + ENVOY_TOKEN}
            if DEBUG: print(dt_string, 'headers:', headers)
            stream = session.get(url, timeout=5, verify=False, headers=headers)
            if DEBUG: print(dt_string, 'stream:', stream.content)
            if stream.status_code == 401:
                print(dt_string,'Failed to autenticate', stream, ' generating new token')
                ENVOY_TOKEN=token_gen(None)
                headers = {"Authorization": "Bearer " + ENVOY_TOKEN}
                if DEBUG: print(dt_string, 'headers after 401:', headers)
                stream = session.get(url, timeout=5, verify=False, headers=headers)
                if DEBUG: print(dt_string, 'stream after 401:', stream.content)
            elif stream.status_code != 200:
                print(dt_string,'Failed connect to Envoy got ', stream)
                if DEBUG: print(dt_string, 'stream after != 200:', stream.content)
            else:
                if is_json_valid(stream.content):
                    if DEBUG: print(dt_string, 'Json Response:', stream.json())
                    json_string = json.dumps(stream.json())
                    print(json_string)
                else:
                    print(dt_string, 'Invalid Json Response:', stream.content)
        except requests.exceptions.RequestException as e:
            print(dt_string, ' Exception fetching stream data: %s' % e)
        time.sleep(delay)

def scrape_stream():
    serial = serialNumber.encode("utf-8")
    ENVOY_PASSWORD=emupwGetMobilePasswd(serial, userName)
    if DEBUG: print(dt_string, 'Envoy password generated')
    if DEBUG: print(dt_string, 'Username:',userName.decode())
    auth = HTTPDigestAuth(userName.decode(), ENVOY_PASSWORD)
    if DEBUG: print(dt_string, 'auth:',auth)
    marker = b'data: '
    while True:
        try:
            url = '%s://%s/stream/meter' % (ENVOY_SCHEME, ENVOY_HOST)
            if DEBUG: print(dt_string, 'Url:', url)
            # Long-lived stream, reconnects are rare, so a shared session gives almost no benefit here. It is used anyway for consistency.
            stream = session.get(url, auth=auth, stream=True, timeout=5)
#            if DEBUG: print(dt_string, 'stream:', stream.content)
            for line in stream.iter_lines():
#                if DEBUG: print(dt_string, 'Line:', line)
                if line.startswith(marker):
                    if DEBUG: print(dt_string, 'Line marker:', line)
                    data = json.loads(line.replace(marker, b''))
#                    if DEBUG: print(dt_string, 'Data:', data)
                    json_string = json.dumps(data)                                   
                    print(json_string)
        except requests.exceptions.RequestException as e:
            print(dt_string, ' Exception fetching stream data: %s' % e)
            time.sleep(max(RETRY_DELAY, 1))

def main():
    #Use url https://envoy.local/production.json
    #stream_thread = threading.Thread(target=scrape_stream_production)

    #Use this for batteries url https://envoy.local/ivp/livedata/status
    #stream_thread = threading.Thread(target=scrape_stream_livedata)  

    #Use url http://envoy.local/ivp/meters/reading
    #stream_thread = threading.Thread(target=scrape_stream_meters)

    if envoy_version == 5:
        stream_thread = threading.Thread(target=scrape_stream)
        stream_thread.start()
    elif BATTERY_INSTALLED:
        stream_thread = threading.Thread(target=scrape_stream_livedata)
        stream_thread.start()        
    elif envoy_version == 8:
        stream_thread = threading.Thread(target=scrape_stream_meters)
        stream_thread.start()
    elif envoy_version == 7:
        stream_thread = threading.Thread(target=scrape_stream_meters)
        stream_thread.start()
    else:
        print(dt_string,'Don''t know what version to use, will not start')

if __name__ == '__main__':
    main()