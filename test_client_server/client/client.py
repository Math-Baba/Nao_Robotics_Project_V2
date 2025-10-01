# -*- coding: utf-8 -*-
import socket
import sys
from naoqi import ALProxy, ALModule, ALBroker
import time
import threading

# Forcer UTF-8 en Python 2.7
reload(sys)
sys.setdefaultencoding('utf-8')

# Configuration Nao
NAO_IP = "11.0.0.147"  # Remplacer par l'IP de votre Nao
NAO_PORT = 9559

# Configuration serveur de reconnaissance vocale
SERVER_HOST = "127.0.0.1"  # IP de votre PC avec le serveur Vosk
SERVER_PORT = 6000

# Variables globales
myBroker = None
audio_sender = None
is_speaking = False


class AudioSenderModule(ALModule):
    """Module NAOqi pour capturer l'audio"""

    def __init__(self, name, socket_conn):
        ALModule.__init__(self, name)
        self.socket = socket_conn
        self.is_running = False
        self.audio = ALProxy("ALAudioDevice")

        # Configuration audio : 16000 Hz, 1 canal (frontal)
        self.sample_rate = 16000
        self.nb_channels = 1  # Mono

    def startProcessing(self):
        """Démarrer la capture audio"""
        self.is_running = True
        try:
            self.audio.setClientPreferences(self.getName(), self.sample_rate, 3, 0)
            self.audio.subscribe(self.getName())
            print("Capture audio démarrée")
        except Exception as e:
            print("Erreur démarrage capture: {}".format(e))
            self.is_running = False

    def processRemote(self, nb_channels, samples_per_channel, timestamp, buffer):
        """Callback appelé pour chaque chunk audio"""
        if self.is_running:
            try:
                audio_data = str(bytearray(buffer))
                self.socket.sendall(audio_data)
            except Exception as e:
                print("Erreur envoi audio: {}".format(e))
                self.is_running = False

    def pauseProcessing(self):
        """Arrêter COMPLÈTEMENT la capture (quand Nao parle)"""
        try:
            self.audio.unsubscribe(self.getName())
            self.audio.setParameter("echoSuppression", True)
            self.audio.setParameter("inputGain", 0)  # Mettre le gain à 0
            print("Microphones désactivés complètement")
        except Exception as e:
            print("Erreur pause: {}".format(e))

    def resumeProcessing(self):
        """Redémarrer COMPLÈTEMENT la capture (après que Nao ait parlé)"""
        try:
            self.audio.setParameter("inputGain", 100)  # Remettre le gain normal
            time.sleep(0.2)
            self.audio.setClientPreferences(self.getName(), self.sample_rate, 3, 0)
            self.audio.subscribe(self.getName())
            print("Microphones réactivés complètement")
        except Exception as e:
            print("Erreur reprise: {}".format(e))

    def stopProcessing(self):
        """Arrêter la capture audio"""
        self.is_running = False
        try:
            self.audio.unsubscribe(self.getName())
            print("Capture audio arrêtée")
        except:
            pass


def nao_say(tts_proxy, text, audio_module):
    """Faire parler Nao en coupant complètement la capture audio"""
    try:
        audio_module.pauseProcessing()
        print("Audio en pause...")
        time.sleep(0.3)

        print(u"Nao dit: {}".format(text))
        tts_proxy.say(text.encode('utf-8'))

        time.sleep(1.5)  # Attente pour éviter l'écho
    finally:
        audio_module.resumeProcessing()
        print("Audio reprend...")
        time.sleep(0.2)


def receive_text(sock, tts_proxy, audio_module):
    """Thread pour recevoir les textes reconnus"""
    buffer = ""
    try:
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
                            print("Mot d'arrêt détecté")
                            audio_module.stopProcessing()
                            break

                time.sleep(0.01)

            except socket.timeout:
                continue
            except Exception as e:
                print("Erreur réception: {}".format(e))
                break
    except Exception as e:
        print("Erreur thread: {}".format(e))


def main():
    global myBroker, audio_sender

    # Créer un broker
    try:
        myBroker = ALBroker("myBroker", "0.0.0.0", 0, NAO_IP, NAO_PORT)
        print("Broker créé")
    except Exception as e:
        print("Erreur création broker: {}".format(e))
        sys.exit(1)

    # Initialiser TTS
    try:
        tts = ALProxy("ALTextToSpeech", NAO_IP, NAO_PORT)
        tts.setLanguage("French")
        tts.setParameter("speed", 90)
        print("Connexion à Nao réussie!")
    except Exception as e:
        print("Erreur de connexion à Nao: {}".format(e))
        myBroker.shutdown()
        sys.exit(1)

    # Connexion serveur
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((SERVER_HOST, SERVER_PORT))
        print("Connecté au serveur de reconnaissance vocale")
    except Exception as e:
        print("Erreur de connexion au serveur: {}".format(e))
        myBroker.shutdown()
        sys.exit(1)

    try:
        audio_sender = AudioSenderModule("AudioSender", sock)

        nao_say(tts, "Bonjour, je suis prêt à écouter.", audio_sender)

        audio_sender.startProcessing()

        receive_thread = threading.Thread(
            target=receive_text, args=(sock, tts, audio_sender)
        )
        receive_thread.daemon = True
        receive_thread.start()

        receive_thread.join()

        nao_say(tts, "Au revoir!", audio_sender)

    except KeyboardInterrupt:
        print("\nInterruption utilisateur")
    except Exception as e:
        print("Erreur: {}".format(e))
    finally:
        if audio_sender:
            audio_sender.stopProcessing()
        sock.close()
        if myBroker:
            myBroker.shutdown()
        print("Client arrêté")


if __name__ == "__main__":
    main()
