#!/usr/bin/env vpython3
# -*- coding: utf-8 -*-
"""
Test script dla nowego interfejsu autoryzacji KSeF.
Pokazuje różne sposoby użycia klasy KSeFAuth.
"""

import sys
from ksef_auth import KSeFAuth


def test_full_flow(firm_number, is_online=False):
    """Test pełnego flow autoryzacji."""
    print("=" * 60)
    print("🧪 TEST: Pełny flow autoryzacji")
    print("=" * 60)

    try:
        # Utwórz instancję autoryzacji
        auth = KSeFAuth(firm_number, is_online)

        # Wykonaj pełny flow
        tokens = auth.full_auth_flow()

        print("\n✅ Test pełnego flow - SUKCES")
        return tokens

    except Exception as e:
        print(f"\n❌ Test pełnego flow - BŁĄD: {e}")
        return None


def test_step_by_step(firm_number, is_online=False):
    """Test wykonywania kroków jeden po drugim."""
    print("=" * 60)
    print("🧪 TEST: Krok po kroku")
    print("=" * 60)

    try:
        auth = KSeFAuth(firm_number, is_online)

        # Krok 1: Challenge
        print("\n📋 Krok 1: Challenge")
        challenge = auth.challenge()

        # Krok 2: Sign
        print("\n📋 Krok 2: Sign")
        signed_xml = auth.sign()

        # Krok 3: XAdES
        print("\n📋 Krok 3: XAdES")
        temp_tokens = auth.xades()

        # Krok 4: Reference (sprawdzenie statusu)
        print("\n📋 Krok 4: Reference")
        status = auth.reference()

        # Krok 5: Redeem
        print("\n📋 Krok 5: Redeem")
        final_tokens = auth.redeem()

        print("\n✅ Test krok po kroku - SUKCES")
        return final_tokens

    except Exception as e:
        print(f"\n❌ Test krok po kroku - BŁĄD: {e}")
        return None


def test_refresh_token(firm_number, is_online=False):
    """Test odświeżania tokenu."""
    print("=" * 60)
    print("🧪 TEST: Odświeżanie tokenu")
    print("=" * 60)

    try:
        auth = KSeFAuth(firm_number, is_online)

        # Sprawdź czy mamy tokeny
        if not auth.is_authenticated():
            print("⚠️  Brak tokenów - wykonuję najpierw autoryzację...")
            auth.full_auth_flow()

        # Odśwież token
        refreshed_tokens = auth.refresh()

        print("\n✅ Test odświeżania tokenu - SUKCES")
        return refreshed_tokens

    except Exception as e:
        print(f"\n❌ Test odświeżania tokenu - BŁĄD: {e}")
        return None


def test_utility_methods(firm_number, is_online=False):
    """Test metod pomocniczych."""
    print("=" * 60)
    print("🧪 TEST: Metody pomocnicze")
    print("=" * 60)

    try:
        auth = KSeFAuth(firm_number, is_online)

        # Sprawdź czy jest autoryzowany
        is_auth = auth.is_authenticated()
        print(f"🔍 Jest autoryzowany: {is_auth}")

        # Pobierz access token
        token = auth.get_access_token()
        if token:
            print(f"🔑 Access Token: {token[:20]}...")
        else:
            print("🔑 Brak access token")

        print("\n✅ Test metod pomocniczych - SUKCES")
        return True

    except Exception as e:
        print(f"\n❌ Test metod pomocniczych - BŁĄD: {e}")
        return False


def demo_simple_usage():
    """Prosty przykład użycia dla dokumentacji."""
    print("=" * 60)
    print("📖 DEMO: Proste użycie")
    print("=" * 60)

    firm_number = 1

    # Najprostszy sposób - jedna linijka
    print("1️⃣ Najprostszy sposób:")
    try:
        auth = KSeFAuth(firm_number, is_online=False)
        tokens = auth.full_auth_flow()
        print("   ✅ Autoryzacja zakończona!")
    except Exception as e:
        print(f"   ❌ Błąd: {e}")

    print("\n2️⃣ Sprawdzenie stanu:")
    try:
        auth = KSeFAuth(firm_number, is_online=False)
        if auth.is_authenticated():
            token = auth.get_access_token()
            print(f"   ✅ Mamy ważny token: {token[:20]}...")
        else:
            print("   ⚠️  Brak ważnych tokenów")
    except Exception as e:
        print(f"   ❌ Błąd: {e}")

    print("\n3️⃣ Odświeżanie tokenu:")
    try:
        auth = KSeFAuth(firm_number, is_online=False)
        refreshed = auth.refresh()
        print("   ✅ Token odświeżony!")
    except Exception as e:
        print(f"   ❌ Błąd: {e}")


def main():
    if len(sys.argv) < 2:
        print("Użycie: python3 test_ksef_auth.py [numer_firmy] [test_type]")
        print("")
        print("test_type:")
        print("  full      - test pełnego flow (domyślnie)")
        print("  step      - test krok po kroku")
        print("  refresh   - test odświeżania tokenu")
        print("  utils     - test metod pomocniczych")
        print("  demo      - demo prostego użycia")
        print("  all       - wszystkie testy")
        print("")
        print("Przykłady:")
        print("  python3 test_ksef_auth.py 1")
        print("  python3 test_ksef_auth.py 1 step")
        print("  python3 test_ksef_auth.py 1 all")
        sys.exit(1)

    firm_number = int(sys.argv[1])
    test_type = sys.argv[2] if len(sys.argv) > 2 else "full"
    is_online = len(sys.argv) > 3 and sys.argv[3] == "o"

    print(f"🚀 Rozpoczynanie testów KSeFAuth")
    print(f"   Firma: {firm_number}")
    print(f"   Typ testu: {test_type}")
    print(f"   Środowisko: {'online' if is_online else 'test'}")

    success_count = 0
    total_tests = 0

    if test_type == "full":
        total_tests = 1
        if test_full_flow(firm_number, is_online):
            success_count += 1

    elif test_type == "step":
        total_tests = 1
        if test_step_by_step(firm_number, is_online):
            success_count += 1

    elif test_type == "refresh":
        total_tests = 1
        if test_refresh_token(firm_number, is_online):
            success_count += 1

    elif test_type == "utils":
        total_tests = 1
        if test_utility_methods(firm_number, is_online):
            success_count += 1

    elif test_type == "demo":
        total_tests = 1
        demo_simple_usage()
        success_count = 1  # demo zawsze "przechodzi"

    elif test_type == "all":
        total_tests = 4

        if test_full_flow(firm_number, is_online):
            success_count += 1

        if test_step_by_step(firm_number, is_online):
            success_count += 1

        if test_refresh_token(firm_number, is_online):
            success_count += 1

        if test_utility_methods(firm_number, is_online):
            success_count += 1

    else:
        print(f"❌ Nieznany typ testu: {test_type}")
        sys.exit(1)

    print("=" * 60)
    print(f"📊 PODSUMOWANIE TESTÓW")
    print(f"✅ Udane: {success_count}/{total_tests}")
    print(f"❌ Nieudane: {total_tests - success_count}/{total_tests}")

    if success_count == total_tests:
        print("🎉 Wszystkie testy przeszły pomyślnie!")
    else:
        print("⚠️  Niektóre testy nie powiodły się.")

    print("=" * 60)


if __name__ == "__main__":
    main()
