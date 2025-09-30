# -*- coding: utf-8 -*-
import vosk
import pyaudio
import json
import socket
from AI_model import ai_response

# Paramètres
HOST = "127.0.0.1"
PORT = 6000
MODEL_PATH = "vosk-model-fr-0.22"

# Charger le modèle Vosk
model = vosk.Model(MODEL_PATH)
rec = vosk.KaldiRecognizer(model, 16000)

# Configurer le micro
p = pyaudio.PyAudio()
stream = p.open(format=pyaudio.paInt16,
                channels=1,
                rate=16000,
                input=True,
                frames_per_buffer=8192)
stream.start_stream()

# Configurer le serveur
server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind((HOST, PORT))
server.listen(1)
print("Serveur en écoute sur {}:{}".format(HOST, PORT))

conn, addr = server.accept()
print("Client connecté:", addr)

try:
    while True:
        data = stream.read(4096, exception_on_overflow=False)
        if rec.AcceptWaveform(data):
            result = json.loads(rec.Result())
            text = result["text"]
            if text.strip() != "":
                print(text)
                response = ai_response(text)
                if response is None:
                    response = "Ok"
                # Envoyer le texte encodé en UTF-8
                conn.sendall((response + "\n").encode("utf-8"))
            if "stop" in text.lower():
                print("Mot clé 'terminé' détecté, arrêt du serveur.")
                break
finally:
    conn.close()
    server.close()
    stream.stop_stream()
    stream.close()
    p.terminate()
    print("Serveur arrêté.")
