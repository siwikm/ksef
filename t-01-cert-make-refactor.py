#!/usr/bin/env vpython3
# *-* coding: utf-8 *-*
import datetime

from cryptography import x509
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

from dataclasses import dataclass
import os
import uuid


@dataclass
class Company:
    name: str
    nip: str
    prefix: str


@dataclass
class Person:
    first_name: str
    last_name: str
    pesel: str


class Main:
    def key_create(self) -> rsa.RSAPrivateKey:
        return rsa.generate_private_key(
            public_exponent=65537, key_size=2048, backend=default_backend()
        )

    def key_save(self, file_name: str, key: rsa.RSAPrivateKey, password: str) -> None:
        # Write our key to disk for safe keeping
        with open(file_name, "wb") as f:
            if not password:
                f.write(
                    key.public_key().public_bytes(
                        encoding=serialization.Encoding.PEM,
                        format=serialization.PublicFormat.SubjectPublicKeyInfo,
                    )
                )
            else:
                f.write(
                    key.private_bytes(
                        encoding=serialization.Encoding.PEM,
                        format=serialization.PrivateFormat.TraditionalOpenSSL,
                        encryption_algorithm=serialization.BestAvailableEncryption(
                            password.encode("utf-8")
                        ),
                    )
                )

    def key_load(self, file_name: str, password: str):
        with open(file_name, "rb") as f:
            private_key = serialization.load_pem_private_key(
                f.read(), password.encode("utf-8"), default_backend()
            )
            return private_key

    def cert_save(self, file_name: str, cert_data: x509.Certificate) -> None:
        with open(file_name, "wb") as f:
            f.write(cert_data.public_bytes(serialization.Encoding.PEM))
        with open(file_name + ".cer", "wb") as f:
            f.write(cert_data.public_bytes(serialization.Encoding.DER))

    def cert_load(self, file_name: str) -> x509.Certificate:
        with open(file_name, "rb") as f:
            return x509.load_pem_x509_certificate(f.read(), default_backend())

    def pk12_save(
        self,
        name: bytes,
        cert: x509.Certificate,
        key: rsa.RSAPrivateKey,
        file_name: str,
        password: str,
    ) -> None:
        data = pkcs12.serialize_key_and_certificates(
            name=name,
            key=key,
            cert=cert,
            cas=[],
            encryption_algorithm=serialization.BestAvailableEncryption(
                password.encode("utf8")
            ),
        )
        with open(file_name, "wb") as f:
            f.write(data)

    def pk12_load(self, file_name: str, password: str):
        with open(file_name, "rb") as fp:
            return pkcs12.load_key_and_certificates(
                fp.read(), password.encode("utf-8"), default_backend()
            )

    def create_cert(
        self,
        key: rsa.RSAPrivateKey,
        file_name: str | None,
        surname: str | None,
        common_name: str,
        nip: str | None = None,
        pesel: str | None = None,
    ) -> x509.Certificate:
        names = [
            x509.NameAttribute(NameOID.COMMON_NAME, common_name),
            x509.NameAttribute(NameOID.COUNTRY_NAME, "PL"),
        ]
        if nip:
            names.extend(
                [
                    x509.NameAttribute(NameOID.ORGANIZATION_NAME, "test"),
                    x509.NameAttribute(NameOID.ORGANIZATION_IDENTIFIER, f"VATPL-{nip}"),
                    x509.NameAttribute(NameOID.SERIAL_NUMBER, f"TINPL-{nip}"),
                    #                x509.NameAttribute(NameOID.SERIAL_NUMBER, f'VATPL-{nip}'),
                ]
            )
        if pesel:
            pesel_names = [
                x509.NameAttribute(NameOID.SERIAL_NUMBER, f"PESEL-{pesel}"),
            ]
            if file_name:
                pesel_names.append(x509.NameAttribute(NameOID.GIVEN_NAME, file_name))
            if surname:
                pesel_names.append(x509.NameAttribute(NameOID.SURNAME, surname))
            names.extend(pesel_names)
        subject = issuer = x509.Name(names)
        return (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime.datetime.now(datetime.timezone.utc))
            .not_valid_after(
                # Our certificate will be valid for 40 years
                datetime.datetime.now(datetime.timezone.utc)
                + datetime.timedelta(days=40 * 365)
            )
            .add_extension(
                x509.BasicConstraints(
                    ca=True,
                    path_length=None,  # pathlen: is equal to the number of CAs/ICAs it can sign
                ),
                critical=True,
            )
            .add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()),
                critical=False,
            )
            .add_extension(
                x509.SubjectKeyIdentifier.from_public_key(key.public_key()),
                critical=False,
            )
            .add_extension(
                x509.KeyUsage(
                    digital_signature=True,
                    content_commitment=False,  # nonRepudiation
                    key_encipherment=False,
                    data_encipherment=False,
                    key_agreement=False,
                    encipher_only=False,
                    decipher_only=False,
                    # ca
                    key_cert_sign=True,
                    crl_sign=True,
                ),
                critical=True,
            )
            .sign(
                # Sign our certificate with our private key
                key,
                hashes.SHA256(),
                default_backend(),
            )
        )

    def main(self) -> None:
        """
        Główna funkcja generująca certyfikaty.
        Wszystkie parametry są konfigurowane wewnętrznie w tej metodzie.
        """
        print("🔧 Generowanie certyfikatów KSeF")
        import sys

        if len(sys.argv) < 2:
            print(
                "Użycie: python3 t-01-cert-make-refactor.py [firma_id] [opcjonalne_parametry]"
            )
            print("")
            print("Przykłady:")
            print("  python3 t-01-cert-make-refactor.py 1")
            print("  python3 t-01-cert-make-refactor.py test-firma")
            print("")
            print(
                "Program wygeneruje certyfikaty dla firm i osób z predefiniowanymi danymi."
            )
            sys.exit(1)

        firma_id = sys.argv[1]

        # =================================================================
        # KONFIGURACJA - zmień tutaj dane firm i osób
        # =================================================================

        # Konfiguracja firm (klucz: firma_id)
        firmy = {
            "1": {
                "nazwa": "Test Firma Sp. z o.o.",
                "nip": "3750687646",
                "prefix": "3750687646",
            },
            "2": {
                "nazwa": "Demo Company Ltd.",
                "nip": "1234567890",
                "prefix": "1234567890",
            },
            "test-firma": {
                "nazwa": "Testowa Firma ABC",
                "nip": "9876543210",
                "prefix": "9876543210",
            },
        }

        # Konfiguracja osób (klucz: firma_id - te same klucze co firmy)
        osoby = {
            "1": {"imie": "Jan", "nazwisko": "Kowalski", "pesel": "80010112345"},
            "2": {"imie": "Anna", "nazwisko": "Nowak", "pesel": "85020223456"},
            "test-firma": {
                "imie": "Piotr",
                "nazwisko": "Testowy",
                "pesel": "90030334567",
            },
        }

        # Sprawdź czy firma_id istnieje w konfiguracji
        if firma_id not in firmy:
            print(f"❌ Nie znaleziono konfiguracji dla firma_id: {firma_id}")
            print(f"✅ Dostępne firma_id: {', '.join(firmy.keys())}")
            sys.exit(1)

        cfg_firma = firmy[firma_id]
        cfg_osoba = osoby.get(firma_id, {})

        print(f"📋 Konfiguracja dla firma_id: {firma_id}")
        print(f"   Firma: {cfg_firma['nazwa']}")
        print(f"   NIP: {cfg_firma['nip']}")
        print(f"   Prefix: {cfg_firma['prefix']}")

        if cfg_osoba:
            print(f"   Osoba: {cfg_osoba['imie']} {cfg_osoba['nazwisko']}")
            print(f"   PESEL: {cfg_osoba['pesel']}")

        print("")

        # =================================================================
        # GENEROWANIE CERTYFIKATÓW
        # =================================================================

        certyfikaty_wygenerowane = []

        # 1. Certyfikat dla firmy
        print("🏢 Generowanie certyfikatu dla firmy...")
        fn, ln, cn, nip, pesel = (
            None,
            None,
            cfg_firma["nazwa"],
            cfg_firma["nip"],
            None,
        )

        pk_firma = self.key_create()
        cert_firma = self.create_cert(pk_firma, fn, ln, cn, nip, pesel)
        name_firma = cfg_firma["prefix"]

        # Zapisz pliki dla firmy
        self.key_save(f"{name_firma}.key.pem", pk_firma, "1234")
        self.cert_save(f"{name_firma}.pem", cert_firma)
        self.pk12_save(b"cert", cert_firma, pk_firma, f"{name_firma}.p12", "1234")

        certyfikaty_wygenerowane.append(
            {
                "typ": "firma",
                "nazwa": cfg_firma["nazwa"],
                "nip": cfg_firma["nip"],
                "pliki": [
                    f"{name_firma}.key.pem",
                    f"{name_firma}.pem",
                    f"{name_firma}.p12",
                ],
            }
        )

        print(f"✅ Certyfikat firmy zapisany jako: {name_firma}.*")

        # 2. Certyfikat dla osoby (jeśli jest konfiguracja)
        if cfg_osoba:
            print("👤 Generowanie certyfikatu dla osoby...")
            fn, ln, cn, nip, pesel = (
                cfg_osoba["imie"],
                cfg_osoba["nazwisko"],
                cfg_osoba["imie"] + " " + cfg_osoba["nazwisko"],
                None,
                cfg_osoba["pesel"],
            )

            pk_osoba = self.key_create()
            cert_osoba = self.create_cert(pk_osoba, fn, ln, cn, nip, pesel)
            name_osoba = cfg_osoba["pesel"]

            # Zapisz pliki dla osoby
            self.key_save(f"{name_osoba}.key.pem", pk_osoba, "1234")
            self.cert_save(f"{name_osoba}.pem", cert_osoba)
            self.pk12_save(b"cert", cert_osoba, pk_osoba, f"{name_osoba}.p12", "1234")

            certyfikaty_wygenerowane.append(
                {
                    "typ": "osoba",
                    "nazwa": cn,
                    "pesel": cfg_osoba["pesel"],
                    "pliki": [
                        f"{name_osoba}.key.pem",
                        f"{name_osoba}.pem",
                        f"{name_osoba}.p12",
                    ],
                }
            )

            print(f"✅ Certyfikat osoby zapisany jako: {name_osoba}.*")

        # =================================================================
        # PODSUMOWANIE
        # =================================================================

        print("")
        print("🎉 Generowanie certyfikatów zakończone!")
        print("=" * 60)

        for cert in certyfikaty_wygenerowane:
            print(f"📋 {cert['typ'].upper()}:")
            print(f"   Nazwa: {cert['nazwa']}")
            if "nip" in cert:
                print(f"   NIP: {cert['nip']}")
            if "pesel" in cert:
                print(f"   PESEL: {cert['pesel']}")
            print("   Pliki:")
            for plik in cert["pliki"]:
                print(f"     - {plik}")
            print("")

        print("🔑 Hasło do wszystkich certyfikatów: 1234")
        print("📁 Wszystkie pliki zostały zapisane w bieżącym katalogu")
        print("")
        print("💡 Użycie certyfikatów:")
        print("   - Pliki .p12 używaj w autoryzacji KSeF")
        print("   - Pliki .pem to certyfikaty publiczne")
        print("   - Pliki .key.pem to klucze prywatne (zaszyfrowane)")
        print("=" * 60)

    def generate_person_certs(self, person: Person) -> str:
        """
        Generate certificates for a person. Create new directory for the person
        and save all generated files there.

        Args:
            person (Person): Person data containing first_name, last_name, and pesel

        Returns:
            str: Path of generated certificate files (directory)
        """

        # Create directory for person certificates
        cert_dir = f"certs_{person.pesel}_{uuid.uuid4().hex[:8]}"
        os.makedirs(cert_dir, exist_ok=True)

        print(
            f"👤 Generowanie certyfikatu dla osoby: {person.first_name} {person.last_name}"
        )

        # Generate certificate for person
        fn, ln, cn, nip, pesel = (
            person.first_name,
            person.last_name,
            f"{person.first_name} {person.last_name}",
            None,
            person.pesel,
        )

        pk_osoba = self.key_create()
        cert_osoba = self.create_cert(pk_osoba, fn, ln, cn, nip, pesel)
        name_osoba = person.pesel

        # Save files for person in the directory
        key_file = os.path.join(cert_dir, f"{name_osoba}.key.pem")
        cert_file = os.path.join(cert_dir, f"{name_osoba}.pem")
        p12_file = os.path.join(cert_dir, f"{name_osoba}.p12")

        self.key_save(key_file, pk_osoba, "1234")
        self.cert_save(cert_file, cert_osoba)
        self.pk12_save(b"cert", cert_osoba, pk_osoba, p12_file, "1234")

        print(f"✅ Certyfikat osoby zapisany w katalogu: {cert_dir}")
        print("   Pliki:")
        print(f"     - {name_osoba}.key.pem")
        print(f"     - {name_osoba}.pem")
        print(f"     - {name_osoba}.p12")
        print("🔑 Hasło do certyfikatu: 1234")

        return cert_dir

    def generate_company_certs(self, company: Company) -> str:
        """
        Generate certificates for a company. Create new directory for the company
        and save all generated files there.

        Args:
            company (Company): Company data containing name, nip, and prefix

        Returns:
            str: Path of generated certificate files (directory)
        """
        import os

        # Create directory for company certificates
        cert_dir = f"certs_{company.prefix}_{uuid.uuid4().hex[:8]}"
        os.makedirs(cert_dir, exist_ok=True)

        print(f"🏢 Generowanie certyfikatu dla firmy: {company.name}")

        # Generate certificate for company
        fn, ln, cn, nip, pesel = (
            None,
            None,
            company.name,
            company.nip,
            None,
        )

        pk_firma = self.key_create()
        cert_firma = self.create_cert(pk_firma, fn, ln, cn, nip, pesel)
        name_firma = company.prefix

        # Save files for company in the directory
        key_file = os.path.join(cert_dir, f"{name_firma}.key.pem")
        cert_file = os.path.join(cert_dir, f"{name_firma}.pem")
        p12_file = os.path.join(cert_dir, f"{name_firma}.p12")

        self.key_save(key_file, pk_firma, "1234")
        self.cert_save(cert_file, cert_firma)
        self.pk12_save(b"cert", cert_firma, pk_firma, p12_file, "1234")

        print(f"✅ Certyfikat firmy zapisany w katalogu: {cert_dir}")
        print("   Pliki:")
        print(f"     - {name_firma}.key.pem")
        print(f"     - {name_firma}.pem")
        print(f"     - {name_firma}.p12")
        print("🔑 Hasło do certyfikatu: 1234")

        return cert_dir


cls = Main()

# Domyślne uruchomienie z argumentami linii poleceń
if __name__ == "__main__":
    # import sys

    # # Sprawdź czy istnieją argumenty
    # if len(sys.argv) > 1:
    #     cls.main()
    # else:
    #     # Przykład użycia nowych metod
    #     print("🔧 Przykład użycia nowych metod generowania certyfikatów:")
    #     print()

    # Utworzenie przykładowej firmy
    test_company = Company(
        name="Michał Siwik JDG",
        nip="7692169700",
        prefix="7692169700",
    )

    # Utworzenie przykładowej osoby
    test_person = Person(first_name="Jan", last_name="Kowalski", pesel="80010112345")

    # Generowanie certyfikatów
    company_dir = cls.generate_company_certs(test_company)
    person_dir = cls.generate_person_certs(test_person)

    print()
    print("✨ Certyfikaty zostały wygenerowane!")
    print(f"📁 Firma: {company_dir}")
    print(f"📁 Osoba: {person_dir}")
    print()
    print("💡 Aby użyć starej funkcjonalności z argumentami:")
    print("   python3 t-01-cert-make-refactor.py 1")
