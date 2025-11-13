# KSeF Authentication Refactored

Kompletna refaktoryzacja procesu autoryzacji KSeF w jednej klasie z prostym interfejsem.

## 🚀 Szybki start

### Najprostsze użycie
```python
from ksef_auth import KSeFAuth

# Pełna autoryzacja w jednej linii
auth = KSeFAuth(firm_number=1, is_online=False)  # False = środowisko testowe
tokens = auth.full_auth_flow()

# Teraz masz pełne tokeny autoryzacji!
access_token = auth.get_access_token()
```

### Użycie z terminala
```bash
# Autoryzacja dla firmy 1 w środowisku testowym
python3 ksef_auth.py 1

# Autoryzacja dla firmy 1 w środowisku online (produkcyjnym)
python3 ksef_auth.py 1 o
```

## 📋 Dostępne metody

### Metody główne (krok po kroku)
```python
auth = KSeFAuth(firm_number=1)

# Krok 1: Pobierz challenge z API
challenge = auth.challenge()

# Krok 2: Podpisz dokument XAdES
signed_xml = auth.sign(p12_password='1234')

# Krok 3: Wyślij podpisany dokument
temp_tokens = auth.xades()

# Krok 4: Sprawdź status autoryzacji (opcjonalne)
status = auth.reference()

# Krok 5: Zamień na pełne tokeny
final_tokens = auth.redeem()

# Krok 6: Odśwież tokeny (gdy potrzeba)
refreshed_tokens = auth.refresh()
```

### Metody pomocnicze
```python
# Sprawdź czy jesteś autoryzowany
if auth.is_authenticated():
    print("Masz ważne tokeny!")

# Pobierz aktualny access token
token = auth.get_access_token()

# Wyczyść pliki tymczasowe
auth.cleanup_temp_files()
```

### Metoda all-in-one
```python
# Wykonaj cały flow autoryzacji automatycznie
tokens = auth.full_auth_flow(p12_password='1234')
```

## 🔧 Konfiguracja

Klasa używa `ksefconfig.py` do konfiguracji. Upewnij się, że masz:

1. **Plik certyfikatu PKCS#12**: `{prefix}.p12`
2. **Hasło do certyfikatu**: domyślnie `'1234'`
3. **Konfigurację ksefconfig.py**

## 📁 Pliki generowane

```
{prefix}-auth.xml          # XML dokumentu autoryzacji
{prefix}-auth.xml.xades    # Podpisany dokument XAdES
{prefix}-auth.temp.json    # Tokeny tymczasowe
{prefix}-auth.json         # Pełne tokeny (access + refresh)
```

Gdzie `{prefix}` to prefix z ksefconfig (np. `3750687646`).

## 🧪 Testowanie

```bash
# Test pełnego flow
python3 test_ksef_auth.py 1

# Test krok po kroku
python3 test_ksef_auth.py 1 step

# Test odświeżania tokenu
python3 test_ksef_auth.py 1 refresh

# Demo prostego użycia
python3 test_ksef_auth.py 1 demo

# Wszystkie testy
python3 test_ksef_auth.py 1 all
```

## 🎯 Przykłady użycia

### Proste użycie w skrypcie
```python
from ksef_auth import KSeFAuth

def get_ksef_token():
    auth = KSeFAuth(firm_number=1, is_online=False)
    
    if auth.is_authenticated():
        return auth.get_access_token()
    else:
        tokens = auth.full_auth_flow()
        return tokens['accessToken']['token']

# Użycie
token = get_ksef_token()
print(f"Mój token: {token}")
```

### Obsługa wygasłych tokenów
```python
from ksef_auth import KSeFAuth

def get_fresh_token():
    auth = KSeFAuth(firm_number=1)
    
    try:
        # Spróbuj odświeżyć istniejący token
        tokens = auth.refresh()
        return tokens['accessToken']['token']
    except:
        # Jeśli odświeżanie nie działa, wykonaj pełną autoryzację
        tokens = auth.full_auth_flow()
        return tokens['accessToken']['token']
```

### Integracja z innymi skryptami
```python
from ksef_auth import KSeFAuth

class MyKSeFClient:
    def __init__(self, firm_number):
        self.auth = KSeFAuth(firm_number)
        self.ensure_authenticated()
    
    def ensure_authenticated(self):
        if not self.auth.is_authenticated():
            self.auth.full_auth_flow()
    
    def get_headers(self):
        return {
            'Authorization': f'Bearer {self.auth.get_access_token()}',
            'Content-Type': 'application/json'
        }
    
    def make_request(self, url, data=None):
        headers = self.get_headers()
        # ... reszta logiki request
```

## ⚡ Różnice względem starych skryptów

### Stare podejście (6 osobnych skryptów)
```bash
python3 t-03-auth-01-challenge.py 1
python3 t-03-auth-02-sign.py 1
python3 t-03-auth-03-xades.py 1
python3 t-03-auth-04-reference.py 1
python3 t-03-auth-05-redeem.py 1
python3 t-03-auth-06-refresh.py 1
```

### Nowe podejście (1 klasa)
```python
auth = KSeFAuth(1)
auth.full_auth_flow()  # Zastępuje pierwsze 5 skryptów
auth.refresh()         # Zastępuje 6. skrypt
```

## 🔒 Bezpieczeństwo

- Tokeny są automatycznie zapisywane w plikach JSON
- Pliki tymczasowe można usunąć po autoryzacji
- Hasła do certyfikatów nie są hardkodowane w domyślnym użyciu
- Możliwość weryfikacji łańcucha certyfikatów

## 🐛 Rozwiązywanie problemów

### Błąd: "Nie można zaimportować ksefconfig"
Upewnij się, że masz plik `ksefconfig.py` w tym samym katalogu.

### Błąd: "Nie znaleziono pliku certyfikatu"
Sprawdź czy masz plik `{prefix}.p12` z certyfikatem.

### Błąd: "Błąd wczytywania certyfikatu"
Sprawdź hasło do certyfikatu (domyślnie `'1234'`).

### Błąd: "HTTP 401" w refresh()
Token refresh wygasł, wykonaj pełną autoryzację ponownie.

## 🎉 Zalety refaktoryzacji

✅ **Prostszy interfejs** - jedna klasa zamiast 6 skryptów  
✅ **Lepsze zarządzanie stanem** - tokeny w pamięci i plikach  
✅ **Obsługa błędów** - try/catch z opisowymi komunikatami  
✅ **Elastyczność** - można wykonywać kroki pojedynczo lub wszystkie na raz  
✅ **Reużywalność** - łatwa integracja z innymi skryptami  
✅ **Debugging** - szczegółowe logi każdego kroku  
✅ **Cleanup** - możliwość usunięcia plików tymczasowych  

## 📝 TODO / Możliwe rozszerzenia

- [ ] Automatyczne sprawdzanie ważności tokenów
- [ ] Retry mechanizm przy błędach sieciowych  
- [ ] Asynchroniczna wersja metod
- [ ] Integracja z keyring do bezpiecznego przechowywania haseł
- [ ] Logging do plików
- [ ] Walidacja certyfikatów przed użyciem