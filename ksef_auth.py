#!/usr/bin/env vpython3
# -*- coding: utf-8 -*-
"""
KSeF Authentication Module
Refaktoryzacja całego procesu autoryzacji KSeF w jednej klasie z prostym interfejsem.

Flow autoryzacji:
1. challenge() - pobierz challenge z API
2. sign() - podpisz dokument autoryzacji XAdES
3. xades() - wyślij podpisany dokument i otrzymaj tokeny
4. reference() - sprawdź status autoryzacji
5. redeem() - zamień token tymczasowy na pełny access token
6. refresh() - odśwież access token używając refresh token

Użycie:
    auth = KSeFAuth(firm_number, is_online=True)
    auth.full_auth_flow()  # Lub poszczególne kroki
"""

import json
import requests
import sys
from lxml import etree
from cryptography import x509
from cryptography.hazmat import backends
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.serialization import pkcs12
from endesive import xades

try:
    from ksefconfig import Config
except ImportError:
    print("❌ Nie można zaimportować ksefconfig. Upewnij się, że plik istnieje.")
    sys.exit(1)


class KSeFAuth:
    """
    Klasa do obsługi całego procesu autoryzacji KSeF z prostym interfejsem.
    """

    def __init__(self, firm_number, is_online=True):
        """
        Inicjalizuj autoryzację KSeF.

        Args:
            firm_number (int): Numer firmy (1, 2, 3, etc.)
            is_online (bool): True dla środowiska online, False dla offline
        """
        self.cfg = Config(firm_number, is_online)
        self.challenge_data = None
        self.auth_xml = None
        self.signed_xml = None
        self.temp_tokens = None
        self.final_tokens = None

        # Pliki tymczasowe
        self.auth_xml_file = f"{self.cfg.prefix}-auth.xml"
        self.signed_xml_file = f"{self.cfg.prefix}-auth.xml.xades"
        self.temp_tokens_file = f"{self.cfg.prefix}-auth.temp.json"
        self.final_tokens_file = f"{self.cfg.prefix}-auth.json"

        print(f"🔧 Inicjalizacja autoryzacji KSeF")
        print(f"   Firma: {firm_number} ({'online' if is_online else 'offline'})")
        print(f"   URL: {self.cfg.url}")
        print(f"   NIP: {self.cfg.nip}")
        print(f"   Prefix: {self.cfg.prefix}")

    def challenge(self):
        """
        Krok 1: Pobierz challenge z API KSeF.

        Returns:
            str: Challenge string z API
        """
        print("🔑 Krok 1: Pobieranie challenge...")

        try:
            resp = requests.post(f"{self.cfg.url}/api/v2/auth/challenge", timeout=5)

            if resp.status_code != 200:
                raise Exception(f"HTTP {resp.status_code}: {resp.text}")

            data = resp.json()
            self.challenge_data = data["challenge"]

            print(f"✅ Challenge otrzymany: {self.challenge_data[:20]}...")

            # Wygeneruj XML autoryzacji
            self._generate_auth_xml()

            return self.challenge_data

        except Exception as e:
            print(f"❌ Błąd pobierania challenge: {e}")
            raise

    def _generate_auth_xml(self):
        """Generuje XML dokumentu autoryzacji z challenge."""
        if not self.challenge_data:
            raise Exception("Brak challenge. Najpierw wywołaj challenge()")

        # Dla większości przypadków policy nie jest potrzebne
        policy = ""

        auth_xml = f"""\
<?xml version="1.0" encoding="utf-8"?>
<AuthTokenRequest xmlns="http://ksef.mf.gov.pl/auth/token/2.0">
  <Challenge>{self.challenge_data}</Challenge>
  <ContextIdentifier>
    <Nip>{self.cfg.nip}</Nip>
  </ContextIdentifier>
  <SubjectIdentifierType>certificateSubject</SubjectIdentifierType>
{policy}
</AuthTokenRequest>
"""

        self.auth_xml = auth_xml

        # Zapisz do pliku
        with open(self.auth_xml_file, "wt", encoding="utf-8") as fp:
            fp.write(auth_xml)

        print(f"✅ XML autoryzacji zapisany: {self.auth_xml_file}")

    def sign(self, p12_password="1234"):
        """
        Krok 2: Podpisz dokument autoryzacji XAdES.

        Args:
            p12_password (str): Hasło do certyfikatu PKCS#12

        Returns:
            bytes: Podpisany dokument XML
        """
        print("✍️  Krok 2: Podpisywanie dokumentu XAdES...")

        if not self.auth_xml:
            raise Exception("Brak XML autoryzacji. Najpierw wywołaj challenge()")

        try:
            # Wczytaj certyfikat PKCS#12
            p12_file = f"{self.cfg.prefix}.p12"
            p12pk, p12pc, p12oc = self._load_pfx(p12_file, p12_password)

            # Funkcja podpisywania
            def signproc(tosign, algosig):
                sig = p12pk.sign(
                    tosign,
                    padding.PKCS1v15(),
                    getattr(hashes, algosig.upper())(),
                )
                return sig

            cert = p12pc
            certcontent = cert.public_bytes(serialization.Encoding.DER)

            # Podpisz XAdES
            cls = xades.BES()
            doc = cls.enveloping(
                "dokument.xml",
                self.auth_xml.encode("utf-8"),
                "application/xml",
                cert,
                certcontent,
                signproc,
                False,
                True,
            )

            # Konwertuj do XML
            signed_data = etree.tostring(
                doc, encoding="UTF-8", xml_declaration=True, standalone=False
            )
            self.signed_xml = signed_data

            # Zapisz do pliku
            with open(self.signed_xml_file, "wb") as fp:
                fp.write(signed_data)

            print(f"✅ Dokument podpisany XAdES: {self.signed_xml_file}")
            return signed_data

        except Exception as e:
            print(f"❌ Błąd podpisywania: {e}")
            raise

    def _load_pfx(self, file_path, password):
        """Wczytaj certyfikat PKCS#12."""
        try:
            with open(file_path, "rb") as fp:
                return pkcs12.load_key_and_certificates(
                    fp.read(), password.encode("utf8"), backends.default_backend()
                )
        except FileNotFoundError:
            raise Exception(f"Nie znaleziono pliku certyfikatu: {file_path}")
        except Exception as e:
            raise Exception(f"Błąd wczytywania certyfikatu: {e}")

    def xades(self, verify_certificate_chain=False):
        """
        Krok 3: Wyślij podpisany dokument i otrzymaj tokeny tymczasowe.

        Args:
            verify_certificate_chain (bool): Czy weryfikować łańcuch certyfikatów

        Returns:
            dict: Tokeny tymczasowe i reference number
        """
        print("📤 Krok 3: Wysyłanie podpisanego dokumentu...")

        if not self.signed_xml:
            raise Exception("Brak podpisanego XML. Najpierw wywołaj sign()")

        try:
            resp = requests.post(
                f"{self.cfg.url}/api/v2/auth/xades-signature?verifyCertificateChain={str(verify_certificate_chain).lower()}",
                data=self.signed_xml,
                headers={
                    "Content-Type": "application/xml",
                },
                timeout=5,
            )

            if resp.status_code != 202:
                raise Exception(f"HTTP {resp.status_code}: {resp.text}")

            data = resp.json()
            self.temp_tokens = data

            # Zapisz tokeny tymczasowe
            with open(self.temp_tokens_file, "wt", encoding="utf-8") as fp:
                fp.write(json.dumps(data, indent=2))

            print(f"✅ Tokeny tymczasowe otrzymane")
            print(
                f"   Authentication Token: {data['authenticationToken']['token'][:20]}..."
            )
            print(f"   Ważny do: {data['authenticationToken']['validUntil']}")
            print(f"   Reference Number: {data['referenceNumber']}")

            return data

        except Exception as e:
            print(f"❌ Błąd wysyłania XAdES: {e}")
            raise

    def reference(self):
        """
        Krok 4: Sprawdź status autoryzacji.

        Returns:
            dict: Status autoryzacji
        """
        print("🔍 Krok 4: Sprawdzanie statusu autoryzacji...")

        if not self.temp_tokens:
            raise Exception("Brak tokenów tymczasowych. Najpierw wywołaj xades()")

        try:
            resp = requests.get(
                f"{self.cfg.url}/api/v2/auth/{self.temp_tokens['referenceNumber']}",
                headers={
                    "Authorization": f"Bearer {self.temp_tokens['authenticationToken']['token']}",
                },
                timeout=5,
            )

            if resp.status_code not in (200, 202):
                raise Exception(f"HTTP {resp.status_code}: {resp.text}")

            data = resp.json()

            print(f"✅ Status autoryzacji sprawdzony")
            print(f"   Start: {data['startDate']}")
            print(f"   Metoda: {data['authenticationMethod']}")
            print(f"   Token wykorzystany: {data['isTokenRedeemed']}")
            print(f"   Status: {data['status']}")

            return data

        except Exception as e:
            print(f"❌ Błąd sprawdzania statusu: {e}")
            raise

    def redeem(self):
        """
        Krok 5: Zamień token tymczasowy na pełny access token.

        Returns:
            dict: Pełne tokeny (access + refresh)
        """
        print("🎫 Krok 5: Zamienianie na pełne tokeny...")

        if not self.temp_tokens:
            raise Exception("Brak tokenów tymczasowych. Najpierw wywołaj xades()")

        try:
            resp = requests.post(
                f"{self.cfg.url}/api/v2/auth/token/redeem",
                headers={
                    "Authorization": f"Bearer {self.temp_tokens['authenticationToken']['token']}",
                },
                timeout=5,
            )

            if resp.status_code != 200:
                raise Exception(f"HTTP {resp.status_code}: {resp.text}")

            data = resp.json()
            self.final_tokens = data

            # Zapisz pełne tokeny
            with open(self.final_tokens_file, "wt", encoding="utf-8") as fp:
                fp.write(json.dumps(data, indent=2))

            print(f"✅ Pełne tokeny otrzymane")
            print(f"   Access Token: {data['accessToken']['token'][:20]}...")
            print(f"   Ważny do: {data['accessToken']['validUntil']}")
            print(f"   Refresh Token: {data['refreshToken']['token'][:20]}...")
            print(f"   Zapisano: {self.final_tokens_file}")

            return data

        except Exception as e:
            print(f"❌ Błąd zamiany tokenów: {e}")
            raise

    def refresh(self):
        """
        Krok 6: Odśwież access token używając refresh token.

        Returns:
            dict: Odświeżone tokeny
        """
        print("🔄 Krok 6: Odświeżanie access token...")

        # Wczytaj tokeny jeśli nie są w pamięci
        if not self.final_tokens:
            try:
                with open(self.final_tokens_file, "rt", encoding="utf-8") as fp:
                    self.final_tokens = json.loads(fp.read())
            except FileNotFoundError:
                raise Exception(f"Brak pliku z tokenami: {self.final_tokens_file}")

        try:
            resp = requests.post(
                f"{self.cfg.url}/api/v2/auth/token/refresh",
                headers={
                    "Authorization": f"Bearer {self.final_tokens['refreshToken']['token']}",
                },
                timeout=5,
            )

            if resp.status_code != 200:
                raise Exception(f"HTTP {resp.status_code}: {resp.text}")

            data = resp.json()

            # Zaktualizuj tokeny
            self.final_tokens.update(data)

            # Zapisz zaktualizowane tokeny
            with open(self.final_tokens_file, "wt", encoding="utf-8") as fp:
                fp.write(json.dumps(self.final_tokens, indent=2))

            print(f"✅ Tokeny odświeżone")
            print(f"   Nowy Access Token: {data['accessToken']['token'][:20]}...")
            print(f"   Ważny do: {data['accessToken']['validUntil']}")
            print(f"   Zaktualizowano: {self.final_tokens_file}")

            return self.final_tokens

        except Exception as e:
            print(f"❌ Błąd odświeżania tokenów: {e}")
            raise

    def full_auth_flow(self, p12_password="1234"):
        """
        Wykonaj pełny flow autoryzacji (kroki 1-5).

        Args:
            p12_password (str): Hasło do certyfikatu PKCS#12

        Returns:
            dict: Pełne tokeny autoryzacji
        """
        print("🚀 Rozpoczynanie pełnego flow autoryzacji KSeF...")
        print("=" * 60)

        try:
            # Krok 1: Challenge
            self.challenge()

            # Krok 2: Sign
            self.sign(p12_password)

            # Krok 3: XAdES
            self.xades()

            # Krok 4: Reference (opcjonalne sprawdzenie statusu)
            self.reference()

            # Krok 5: Redeem
            result = self.redeem()

            print("=" * 60)
            print("🎉 Autoryzacja zakończona pomyślnie!")
            print(f"✅ Access token ważny do: {result['accessToken']['validUntil']}")
            print(f"📁 Tokeny zapisane w: {self.final_tokens_file}")

            return result

        except Exception as e:
            print("=" * 60)
            print(f"💥 Autoryzacja nie powiodła się: {e}")
            raise

    def is_authenticated(self):
        """
        Sprawdź czy mamy ważne tokeny autoryzacji.

        Returns:
            bool: True jeśli mamy ważne tokeny
        """
        try:
            if not self.final_tokens:
                with open(self.final_tokens_file, "rt", encoding="utf-8") as fp:
                    self.final_tokens = json.loads(fp.read())

            # Tutaj można dodać sprawdzanie czy token nie wygasł
            return "accessToken" in self.final_tokens

        except (FileNotFoundError, json.JSONDecodeError):
            return False

    def get_access_token(self):
        """
        Pobierz aktualny access token.

        Returns:
            str: Access token lub None
        """
        if self.is_authenticated():
            return self.final_tokens["accessToken"]["token"]
        return None

    def cleanup_temp_files(self):
        """Usuń pliki tymczasowe autoryzacji."""
        import os

        temp_files = [self.auth_xml_file, self.signed_xml_file, self.temp_tokens_file]

        for file_path in temp_files:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    print(f"🗑️  Usunięto: {file_path}")
            except Exception as e:
                print(f"⚠️  Nie można usunąć {file_path}: {e}")


# Przykład użycia
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(
            "Użycie: python3 ksef_auth.py [numer_firmy] [opcjonalnie: 'o' dla online]"
        )
        print("Przykład: python3 ksef_auth.py 1")
        print("Przykład: python3 ksef_auth.py 1 o")
        sys.exit(1)

    firm_number = int(sys.argv[1])
    is_online = len(sys.argv) > 2 and sys.argv[2] == "o"

    # Wykonaj pełną autoryzację
    auth = KSeFAuth(firm_number, is_online)
    tokens = auth.full_auth_flow()

    # Opcjonalnie: usuń pliki tymczasowe
    # auth.cleanup_temp_files()
