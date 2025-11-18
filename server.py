from flask import Flask, request
from pywps import Service
from wps.profile_process import ProfileProcess
from wps.solar_exposure import SolarExposure
import logging

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

app = Flask(__name__)

# Configuration CORS
@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
    response.headers.add('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
    return response

# Service WPS
processes = [ProfileProcess(),SolarExposure(),]
service = Service(processes, ['pywps.cfg'])

@app.route('/wps', methods=['GET', 'POST', 'OPTIONS'])
def wps():
    if request.method == 'OPTIONS':
        return '', 200
    return service

if __name__ == '__main__':
    print("=" * 50)
    print("🚀 Serveur WPS démarré sur http://localhost:5000/wps")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=True)