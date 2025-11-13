#!/usr/bin/env vpython3
# -*- coding: utf-8 -*-
"""
Skrypt do sprawdzania statusu faktury w systemie KSeF.
Pozwala na sprawdzenie statusu faktury po numerze referencyjnym.

Użycie: python3 t-21-check-fv-status.py [numer_firmy] [invoice_reference_number]
Przykład: python3 t-21-check-fv-status.py 1 20251007-EE-1BA4776000-BDD2EB50B3-42
"""

import json
import sys
import time
import requests
from datetime import datetime


class KSeFInvoiceStatusChecker:
    def __init__(self, cfg):
        self.cfg = cfg
        # Wczytaj tokeny uwierzytelniania
        with open(f"{cfg.prefix}-auth.json", "rt") as fp:
            self.auth = json.loads(fp.read())

        self.access_token = self.auth["accessToken"]["token"]

    def get_headers(self):
        """Zwraca nagłówki HTTP z tokenem autoryzacji"""
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    def get_session_ref_from_invoice_ref(self, invoice_ref):
        """
        Wyciąga numer referencyjny sesji z numeru referencyjnego faktury.
        Format: YYYYMMDD-EE-SessionRef-InvoiceRef-XX
        """
        try:
            parts = invoice_ref.split("-")
            if len(parts) >= 4 and parts[1] == "EE":
                # Format: 20251007-EE-1BA4776000-BDD2EB50B3-42
                # Sesja to prawdopodobnie: 20251007-SO-1BA4776000-...
                session_ref = f"{parts[0]}-SO-{parts[2]}-{parts[3]}"
                return session_ref
            else:
                print("⚠️  Nie można wyciągnąć numeru sesji z numeru faktury")
                return None
        except Exception as e:
            print(f"❌ Błąd parsowania numeru faktury: {e}")
            return None

    def check_invoice_status_by_session(self, session_ref, invoice_ref):
        """Sprawdza status faktury poprzez sesję"""
        print(f"🔍 Sprawdzanie statusu faktury przez sesję...")
        print(f"   Sesja: {session_ref}")
        print(f"   Faktura: {invoice_ref}")

        try:
            response = requests.get(
                f"{self.cfg.url}/api/v2/sessions/{session_ref}/invoices/{invoice_ref}",
                headers=self.get_headers(),
                timeout=15,
            )

            if response.status_code == 200:
                invoice_data = response.json()
                return self.display_invoice_status(invoice_data)
            elif response.status_code == 404:
                print("❌ Faktura nie została znaleziona")
                print("   Sprawdź czy numer referencyjny jest poprawny")
                return False
            else:
                print(f"❌ Błąd API: {response.status_code}")
                print(f"   Odpowiedź: {response.text}")
                return False

        except Exception as e:
            print(f"❌ Błąd sprawdzania statusu: {e}")
            return False

    def check_invoice_status_by_ksef_number(self, ksef_number):
        """Sprawdza status faktury po numerze KSeF"""
        print(f"🔍 Sprawdzanie statusu faktury po numerze KSeF: {ksef_number}")

        try:
            response = requests.get(
                f"{self.cfg.url}/api/v2/invoices/ksef/{ksef_number}",
                headers=self.get_headers(),
                timeout=15,
            )

            if response.status_code == 200:
                invoice_data = response.json()
                return self.display_ksef_invoice_info(invoice_data)
            elif response.status_code == 404:
                print("❌ Faktura o podanym numerze KSeF nie została znaleziona")
                return False
            else:
                print(f"❌ Błąd API: {response.status_code}")
                print(f"   Odpowiedź: {response.text}")
                return False

        except Exception as e:
            print(f"❌ Błąd sprawdzania statusu: {e}")
            return False

    def search_invoice_by_reference(self, invoice_ref):
        """Wyszukuje fakturę po numerze referencyjnym używając endpoint wyszukiwania"""
        print(f"🔍 Wyszukiwanie faktury: {invoice_ref}")

        # Spróbuj wyszukać fakturę używając endpoint query
        try:
            # Użyj endpoint do wyszukiwania faktur
            search_params = {"invoiceReferenceNumber": invoice_ref}

            response = requests.get(
                f"{self.cfg.url}/api/v2/invoices/search",
                headers=self.get_headers(),
                params=search_params,
                timeout=15,
            )

            if response.status_code == 200:
                search_results = response.json()
                invoices = search_results.get("invoiceList", [])

                if invoices:
                    print(f"✅ Znaleziono {len(invoices)} faktur(ę)")
                    # Pokaż pierwszą znalezioną fakturę
                    return self.display_search_results(invoices)
                else:
                    print("❌ Nie znaleziono faktury o podanym numerze referencyjnym")
                    return False

            elif response.status_code == 400:
                print(f"❌ Błędne parametry wyszukiwania: {response.text}")
                return False
            elif response.status_code == 404:
                print("❌ Endpoint wyszukiwania nie został znaleziony")
                return False
            else:
                print(f"❌ Błąd API wyszukiwania: {response.status_code}")
                print(f"   Odpowiedź: {response.text}")
                return False

        except Exception as e:
            print(f"❌ Błąd wyszukiwania faktury: {e}")
            return False

    def display_search_results(self, invoices):
        """Wyświetla wyniki wyszukiwania faktur"""
        print("\n" + "=" * 60)
        print("📋 WYNIKI WYSZUKIWANIA FAKTUR")
        print("=" * 60)

        for i, invoice in enumerate(invoices[:3], 1):  # Maksymalnie 3 faktury
            print(f"\n🧾 Faktura {i}:")
            print(f"   Numer ref: {invoice.get('invoiceReferenceNumber', 'N/A')}")
            print(f"   Numer KSeF: {invoice.get('ksefNumber', 'N/A')}")
            print(
                f"   Status: {invoice.get('invoiceStatus', {}).get('description', 'N/A')}"
            )

            # Sprawdź szczegóły pierwszej faktury
            if i == 1:
                ksef_number = invoice.get("ksefNumber")
                if ksef_number:
                    print(f"\n🔍 Pobieranie szczegółów faktury {ksef_number}...")
                    return self.check_invoice_status_by_ksef_number(ksef_number)

        print("=" * 60)
        return True

    def generate_session_variants(self, invoice_ref):
        """Generuje możliwe warianty numeru sesji na podstawie numeru faktury"""
        variants = []

        try:
            parts = invoice_ref.split("-")
            if len(parts) >= 4:
                date_part = parts[0]  # 20251007
                session_id = parts[2]  # 1BA4776000

                # Różne warianty formatów sesji
                variants.extend(
                    [
                        f"{date_part}-SO-{session_id}-{parts[3]}",  # Standard online
                        f"{date_part}-SB-{session_id}-{parts[3]}",  # Batch
                        f"{date_part}-SO-{session_id}",  # Bez końcówki
                        f"{date_part}-SB-{session_id}",  # Batch bez końcówki
                    ]
                )

                # Dodaj warianty z różnymi końcówkami
                for suffix in ["01", "02", "03", "04", "05"]:
                    variants.extend(
                        [
                            f"{date_part}-SO-{session_id}-{suffix}",
                            f"{date_part}-SB-{session_id}-{suffix}",
                        ]
                    )

        except Exception:
            pass

        return variants

    def display_invoice_status(self, invoice_data):
        """Wyświetla szczegółowy status faktury"""
        print("\n" + "=" * 60)
        print("📋 STATUS FAKTURY")
        print("=" * 60)

        # Podstawowe informacje
        print(
            f"Numer referencyjny: {invoice_data.get('invoiceReferenceNumber', 'N/A')}"
        )

        # Status
        status_info = invoice_data.get("status", {})
        status_code = status_info.get("code", "N/A")
        status_desc = status_info.get("description", "N/A")

        # Kolorowe statusy
        if "accepted" in status_desc.lower() or "processed" in status_desc.lower():
            status_icon = "✅"
        elif "error" in status_desc.lower() or "rejected" in status_desc.lower():
            status_icon = "❌"
        elif "processing" in status_desc.lower():
            status_icon = "⏳"
        else:
            status_icon = "ℹ️"

        print(f"Status: {status_icon} {status_desc} (kod: {status_code})")

        # Numer KSeF (jeśli dostępny)
        ksef_number = invoice_data.get("ksefNumber")
        if ksef_number:
            print(f"Numer KSeF: {ksef_number}")

        # Hash faktury
        invoice_hash = invoice_data.get("invoiceHash")
        if invoice_hash:
            print(f"Hash faktury: {invoice_hash}")

        # Daty
        acquisition_date = invoice_data.get("acquisitionDate")
        if acquisition_date:
            print(f"Data przejęcia: {acquisition_date}")

        processing_date = invoice_data.get("processingDate")
        if processing_date:
            print(f"Data przetworzenia: {processing_date}")

        # Błędy (jeśli są)
        errors = invoice_data.get("errors", [])
        if errors:
            print(f"\n❌ BŁĘDY ({len(errors)}):")
            for i, error in enumerate(errors[:5], 1):  # Maksymalnie 5 błędów
                error_code = error.get("code", "N/A")
                error_desc = error.get("description", "N/A")
                print(f"   {i}. [{error_code}] {error_desc}")

            if len(errors) > 5:
                print(f"   ... i {len(errors) - 5} więcej")

        print("=" * 60)
        return True

    def display_ksef_invoice_info(self, invoice_data):
        """Wyświetla informacje o fakturze pobranej po numerze KSeF"""
        print("\n" + "=" * 60)
        print("📋 INFORMACJE O FAKTURZE (KSeF)")
        print("=" * 60)

        # Podstawowe informacje
        print(f"Numer KSeF: {invoice_data.get('ksefNumber', 'N/A')}")
        print(f"Numer faktury: {invoice_data.get('invoiceNumber', 'N/A')}")

        # Daty
        issue_date = invoice_data.get("issueDate")
        if issue_date:
            print(f"Data wystawienia: {issue_date}")

        invoicing_date = invoice_data.get("invoicingDate")
        if invoicing_date:
            print(f"Data fakturowania: {invoicing_date}")

        # Kwoty
        net_amount = invoice_data.get("netAmount")
        gross_amount = invoice_data.get("grossAmount")
        vat_amount = invoice_data.get("vatAmount")
        currency = invoice_data.get("currency", "PLN")

        if net_amount is not None:
            print(f"Kwota netto: {net_amount} {currency}")
        if gross_amount is not None:
            print(f"Kwota brutto: {gross_amount} {currency}")
        if vat_amount is not None:
            print(f"Kwota VAT: {vat_amount} {currency}")

        # Sprzedawca
        seller = invoice_data.get("seller", {})
        if seller:
            print(
                f"Sprzedawca: {seller.get('name', 'N/A')} (NIP: {seller.get('nip', 'N/A')})"
            )

        # Nabywca
        buyer = invoice_data.get("buyer", {})
        if buyer:
            buyer_id = buyer.get("identifier", {})
            buyer_value = buyer_id.get("value", "N/A")
            buyer_type = buyer_id.get("type", "N/A")
            print(f"Nabywca: {buyer.get('name', 'N/A')} ({buyer_type}: {buyer_value})")

        print("=" * 60)
        return True

    def wait_for_processing(
        self, session_ref, invoice_ref, max_attempts=10, interval=3
    ):
        """Czeka na zakończenie przetwarzania faktury"""
        print(f"⏳ Oczekiwanie na przetworzenie faktury...")
        print(f"   Sprawdzanie co {interval} sekund (maksymalnie {max_attempts} prób)")

        for attempt in range(1, max_attempts + 1):
            print(f"\n🔍 Próba {attempt}/{max_attempts}")

            try:
                response = requests.get(
                    f"{self.cfg.url}/api/v2/sessions/{session_ref}/invoices/{invoice_ref}",
                    headers=self.get_headers(),
                    timeout=15,
                )

                if response.status_code == 200:
                    invoice_data = response.json()
                    status_info = invoice_data.get("status", {})
                    status_desc = status_info.get("description", "").lower()

                    if "processed" in status_desc or "accepted" in status_desc:
                        print("✅ Faktura została przetworzona!")
                        return self.display_invoice_status(invoice_data)
                    elif "error" in status_desc or "rejected" in status_desc:
                        print("❌ Faktura została odrzucona!")
                        return self.display_invoice_status(invoice_data)
                    else:
                        print(
                            f"   Status: {status_info.get('description', 'Przetwarzanie...')}"
                        )
                        if attempt < max_attempts:
                            time.sleep(interval)
                else:
                    print(f"❌ Błąd API: {response.status_code}")
                    return False

            except Exception as e:
                print(f"❌ Błąd sprawdzania statusu: {e}")
                if attempt < max_attempts:
                    time.sleep(interval)

        print("⏰ Przekroczono limit prób sprawdzenia statusu")
        return False


def main():
    print(f"DEBUG: sys.argv = {sys.argv}")
    print(f"DEBUG: len(sys.argv) = {len(sys.argv)}")

    if len(sys.argv) < 3:
        print(
            "Użycie: python3 t-21-check-fv-status.py [numer_firmy] [invoice_reference_number]"
        )
        print("Przykłady:")
        print(
            "  python3 t-21-check-fv-status.py 1 20251007-EE-1BA4776000-BDD2EB50B3-42"
        )
        print(
            "  python3 t-21-check-fv-status.py 1 ksef:1234567890-20251007-123456789012-AB"
        )
        print(
            "  python3 t-21-check-fv-status.py 1 20251007-EE-1BA4776000-BDD2EB50B3-42 --wait"
        )
        sys.exit(1)

    # Import konfiguracji po sprawdzeniu argumentów
    import ksefconfig as cfg

    print("args:", sys.argv)
    invoice_reference = sys.argv[1]

    wait_for_completion = "--wait" in sys.argv

    print(f"📋 Sprawdzanie statusu faktury: {invoice_reference}")
    print(f"🌐 URL API: {cfg.url}")
    print(f"👤 Kontekst: {cfg.prefix}")

    # Sprawdź czy to numer KSeF czy numer referencyjny
    if invoice_reference.startswith("ksef:") or len(invoice_reference.split("-")) == 4:
        # To prawdopodobnie numer KSeF
        ksef_number = invoice_reference.replace("ksef:", "")

        checker = KSeFInvoiceStatusChecker(cfg)
        success = checker.check_invoice_status_by_ksef_number(ksef_number)

        if not success:
            print(
                "\n💡 Spróbuj sprawdzić jako numer referencyjny faktury zamiast numeru KSeF"
            )

    else:
        # To numer referencyjny faktury
        checker = KSeFInvoiceStatusChecker(cfg)

        # Najpierw spróbuj automatycznie wykryć sesję
        session_ref = checker.get_session_ref_from_invoice_ref(invoice_reference)

        if session_ref:
            success = checker.check_invoice_status_by_session(
                session_ref, invoice_reference
            )

            if not success:
                print("\n🔍 Automatyczne wykrywanie sesji nie powiodło się.")
                print("   Spróbuję wyszukać fakturę w różnych sesjach...")
                success = checker.search_invoice_by_reference(invoice_reference)
        else:
            success = checker.search_invoice_by_reference(invoice_reference)

        # Opcja czekania na przetworzenie
        if success and wait_for_completion and session_ref:
            print(
                "\n⏳ Opcja --wait aktywna. Oczekiwanie na zakończenie przetwarzania..."
            )
            checker.wait_for_processing(session_ref, invoice_reference)

    if not success:
        print("\n💡 Wskazówki:")
        print("   - Sprawdź czy numer referencyjny jest poprawny")
        print("   - Upewnij się, że masz uprawnienia do odczytu faktury")
        print("   - Spróbuj użyć numeru KSeF zamiast numeru referencyjnego")
        sys.exit(1)


if __name__ == "__main__":
    main()
