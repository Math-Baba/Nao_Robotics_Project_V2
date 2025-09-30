# -*- coding: utf-8 -*-
import speech_recognition as sr
import socket
import time
from AI_model import ai_response

# Paramètres serveur
HOST = "127.0.0.1"
PORT = 6000

# Initialisation du recognizer
recognizer = sr.Recognizer()

# Configurer le serveur
server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind((HOST, PORT))
server.listen(1)
print("Serveur en écoute sur {}:{}".format(HOST, PORT))

conn, addr = server.accept()
print("Client connecté:", addr)

def record_to_text():
    """Enregistre la voix et retourne le texte reconnu"""
    start = time.time()
    try:
        with sr.Microphone() as source:
            print("Parle maintenant...")
            recognizer.adjust_for_ambient_noise(source, duration=0.2)
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
            text = recognizer.recognize_google(audio, language="fr-FR")
            
            # Écriture dans input.txt
            with open("input.txt", "a", encoding="utf-8") as f:
                f.write(text + "\n")
            
            return text
    except sr.WaitTimeoutError:
        print("Aucune parole détectée.")
    except sr.UnknownValueError:
        print("Impossible de comprendre.")
    except sr.RequestError as e:
        print(f"Erreur API Google : {e}")
    finally:
        end = time.time()
        print("Temps d'exécution : {:.2f} secondes".format(end - start))
    return None

# Boucle principale
try:
    while True:
        user_text = record_to_text()
        if user_text:
            print("Texte reconnu:", user_text)
            response = ai_response(user_text)
            if response is None:
                response = "Ok"
            # Envoyer la réponse au client
            conn.sendall((response + "\n").encode("utf-8"))
            
            if "stop" in user_text.lower():
                print("Mot clé 'stop' détecté, arrêt du serveur.")
                break
finally:
    conn.close()
    server.close()
    print("Serveur arrêté.")
