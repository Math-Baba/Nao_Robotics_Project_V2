# -*- coding: utf-8 -*-
import socket
import sys
import time
import threading
from naoqi import ALProxy, ALModule, ALBroker

# Forcer UTF-8 en Python 2.7
reload(sys)
sys.setdefaultencoding('utf-8')

# ================= CONFIGURATION =================
NAO_IP = "11.0.0.147"        # IP de Nao
NAO_PORT = 9559
SERVER_HOST = "127.0.0.1"    # IP PC serveur Vosk
SERVER_PORT = 6000

# Variables globales
myBroker = None
audio_sender = None

# ================= MODULE AUDIO =================
class AudioSenderModule(ALModule):
    """Module NAOqi pour capturer l'audio et l'envoyer au serveur"""
    def __init__(self, name, socket_conn):
        ALModule.__init__(self, name)
        self.socket = socket_conn
        self.audio = ALProxy("ALAudioDevice", NAO_IP, NAO_PORT)
        self.is_running = False

    def startProcessing(self):
        self.is_running = True
        self.audio.setClientPreferences(self.getName(), 16000, 1, 0, 0)
        self.audio.subscribe(self.getName())
        print("Capture audio démarrée")

    def stopProcessing(self):
        self.is_running = False
        try:
            self.audio.unsubscribe(self.getName())
            print("Capture audio arrêtée")
        except:
            pass

    def sendAudio(self, block_size=512):
        """Envoyer continuellement le micro au serveur"""
        while self.is_running:
            try:
                data = self.audio.getFrontMicrophonesChannels()
                pcm_bytes = b"".join([chr(int(x*127)) for x in data[0]])  # float -> byte
                self.socket.sendall(pcm_bytes)
                time.sleep(block_size / 16000.0)
            except Exception as e:
                print("Erreur envoi audio:", e)
                break

# ================= FONCTION TTS =================
def nao_say(tts_proxy, text, audio_module):
    """Faire parler Nao sans qu'il s'écoute"""
    try:
        audio_module.stopProcessing()  # pause micro
        print(u"Nao dit: {}".format(text))
        tts_proxy.say(text.encode('utf-8'))
        time.sleep(0.5)
    finally:
        audio_module.startProcessing()  # reprendre micro

# ================= THREAD RECEPTION TEXTE =================
def receive_text(sock, tts_proxy, audio_module):
    buffer = ""
    while audio_module.is_running:
        try:
            data = sock.recv(1024)
            if not data:
                print("Connexion fermée par le serveur")
                break
            buffer += data
            while '\n' in buffer:
                line, buffer = buffer.split('\n', 1)
                text = line.strip().decode('utf-8')
                if text:
                    print(u"Texte reconnu: {}".format(text))
                    nao_say(tts_proxy, text, audio_module)
                    if u"terminé" in text.lower() or u"stop" in text.lower():
                        audio_module.stopProcessing()
                        return
        except Exception as e:
            print("Erreur réception:", e)
            break

# ================= MAIN =================
def main():
    global myBroker, audio_sender

    # Créer un broker NAOqi
    try:
        myBroker = ALBroker("myBroker", "0.0.0.0", 0, NAO_IP, NAO_PORT)
        print("Broker créé")
    except Exception as e:
        print("Erreur broker:", e)
        sys.exit(1)

    # Proxies Nao
    tts = ALProxy("ALTextToSpeech", NAO_IP, NAO_PORT)
    tts.setLanguage("French")
    tts.setParameter("speed", 90)
    print("Connexion à Nao réussie")

    # Connexion serveur Vosk
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((SERVER_HOST, SERVER_PORT))
    print("Connecté au serveur de reconnaissance vocale")

    # Module audio
    audio_sender = AudioSenderModule("AudioSender", sock)
    audio_sender.startProcessing()

    # Thread envoi audio
    send_thread = threading.Thread(target=audio_sender.sendAudio)
    send_thread.daemon = True
    send_thread.start()

    # Thread réception texte
    receive_thread = threading.Thread(target=receive_text, args=(sock, tts, audio_sender))
    receive_thread.daemon = True
    receive_thread.start()

    try:
        receive_thread.join()
    except KeyboardInterrupt:
        print("Interruption utilisateur")
    finally:
        audio_sender.stopProcessing()
        sock.close()
        if myBroker:
            myBroker.shutdown()
        print("Client Nao arrêté")

if __name__ == "__main__":
    main()
