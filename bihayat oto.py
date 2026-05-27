import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib3
import time
import json
import base64
import random
from datetime import datetime

# SSL uyarılarını kapat
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# API Base URL
base_url = "https://mobileapi.cityhalltr.com"

# SMS gönderme endpoint
send_sms_url = f"{base_url}/api/ClientUser/LoginPhoneWithOtpSendSms"
# SMS doğrulama endpoint
verify_sms_url = f"{base_url}/api/ClientUser/LoginPhoneWithOtpCheckSms"
# Spin endpoint (sabit spin ID - sizin verdiğiniz)
spin_url = "https://mobileapi.cityhalltr.com/api/Loyalty/SpinWin/Spin/9787e6aa-7e3d-4106-a1c0-2c86b07e3bde"

def format_phone_number(phone):
    """Telefon numarasını +90 ile formatlar"""
    digits = ''.join(filter(str.isdigit, phone))
    
    if digits.startswith('0'):
        digits = digits[1:]
    
    if len(digits) == 10:
        return f"+90{digits}"
    elif len(digits) == 11 and digits.startswith('90'):
        return f"+{digits}"
    elif phone.startswith('+90'):
        return phone
    else:
        return phone

def decode_token(token):
    """JWT token'ı decode eder"""
    try:
        parts = token.split('.')
        if len(parts) > 1:
            payload_part = parts[1]
            # Pad ekle
            payload_part += '=' * (4 - len(payload_part) % 4)
            decoded = base64.b64decode(payload_part)
            return json.loads(decoded)
    except:
        return None

def send_otp_sms(phone_number, business_id):
    """Telefon numarasına OTP SMS gönderir"""
    try:
        formatted_phone = format_phone_number(phone_number)
        
        payload = {
            "businessId": business_id,
            "phoneNumber": formatted_phone
        }
        
        headers = {
            "Content-Type": "application/json; charset=UTF-8",
            "Accept-Encoding": "gzip",
            "User-Agent": "okhttp/4.11.0",
            "Host": "mobileapi.cityhalltr.com",
            "Connection": "Keep-Alive"
        }
        
        print(f"\n📱 SMS gönderiliyor: {formatted_phone}")
        
        response = requests.post(
            send_sms_url, 
            json=payload, 
            headers=headers,
            timeout=10, 
            verify=False
        )
        
        if response.status_code == 200:
            print("✅ SMS başarıyla gönderildi!")
            return True
        else:
            print(f"❌ SMS gönderme hatası: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ SMS gönderme hatası: {str(e)}")
        return False

def verify_otp_and_get_token(phone_number, sms_code, business_id):
    """SMS kodunu doğrular ve token alır"""
    try:
        formatted_phone = format_phone_number(phone_number)
        
        payload = {
            "businessId": business_id,
            "phoneNumber": formatted_phone,
            "smsCode": sms_code
        }
        
        headers = {
            "Content-Type": "application/json; charset=UTF-8",
            "Accept-Encoding": "gzip",
            "User-Agent": "okhttp/4.11.0",
            "Host": "mobileapi.cityhalltr.com",
            "Connection": "Keep-Alive"
        }
        
        print(f"\n🔐 SMS kodu doğrulanıyor...")
        
        response = requests.post(
            verify_sms_url, 
            json=payload, 
            headers=headers,
            timeout=10, 
            verify=False
        )
        
        if response.status_code == 200:
            token_data = response.json()
            
            token = None
            user_info = {}
            application_user_id = None
            
            if isinstance(token_data, dict):
                if "token" in token_data:
                    token = token_data["token"]
                if "firstname" in token_data:
                    user_info["firstname"] = token_data["firstname"]
                if "lastname" in token_data:
                    user_info["lastname"] = token_data["lastname"]
                if "email" in token_data:
                    user_info["email"] = token_data["email"]
                if "applicationUserId" in token_data:
                    application_user_id = token_data["applicationUserId"]
            
            if token:
                print("✅ Token başarıyla alındı!")
                
                # Token'ı decode et ve bilgileri göster
                decoded = decode_token(token)
                if decoded:
                    print("\n📦 Token içeriği:")
                    for key, value in decoded.items():
                        print(f"   {key}: {value}")
                    if "ApplicationUserId" in decoded and not application_user_id:
                        application_user_id = decoded["ApplicationUserId"]
                
                return token, user_info, application_user_id
            else:
                print("⚠️ Token bulunamadı")
                return None, None, None
        else:
            print(f"❌ SMS doğrulama başarısız: {response.status_code}")
            return None, None, None
            
    except Exception as e:
        print(f"❌ Token alma hatası: {str(e)}")
        return None, None, None

def check_remaining_spins(token, business_id, application_user_id):
    """Kalan spin hakkını kontrol eder"""
    try:
        # Farklı endpoint'leri dene
        check_urls = [
            f"{base_url}/api/Loyalty/SpinWin/Remaining/{application_user_id}",
            f"{base_url}/api/Loyalty/RemainingSpin",
            f"{base_url}/api/User/SpinStatus",
            f"{base_url}/api/Loyalty/SpinWin/Status"
        ]
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept-Encoding": "gzip",
            "User-Agent": "okhttp/4.11.0",
            "BusinessId": business_id
        }
        
        for url in check_urls:
            try:
                response = requests.get(url, headers=headers, timeout=5, verify=False)
                if response.status_code == 200:
                    data = response.json()
                    print(f"\n📊 Spin Durumu Kontrolü:")
                    print(f"   {json.dumps(data, indent=2)[:200]}")
                    
                    # Farklı formatları kontrol et
                    if isinstance(data, dict):
                        if "remainingSpins" in data:
                            return data["remainingSpins"]
                        elif "remaining" in data:
                            return data["remaining"]
                        elif "spinCount" in data:
                            return data["spinCount"]
                        elif "data" in data and isinstance(data["data"], dict):
                            if "remaining" in data["data"]:
                                return data["data"]["remaining"]
                    return None
            except:
                continue
        return None
    except:
        return None

def send_spin_request_with_retry(i, token, current_spin_url, max_retries=2):
    """Tek bir spin isteği atar - yeniden deneme mekanizmalı"""
    for attempt in range(max_retries):
        try:
            headers = {
                "Authorization": f"Bearer {token}",
                "Accept-Encoding": "gzip",
                "User-Agent": "okhttp/4.11.0",
                "Host": "mobileapi.cityhalltr.com",
                "Connection": "Keep-Alive"
            }
            
            # Her istek arasında kısa bir bekleme
            if i > 1 and attempt == 0:
                time.sleep(random.uniform(0.3, 0.8))
            
            resp = requests.get(current_spin_url, headers=headers, timeout=15, verify=False)
            
            result = {
                "index": i,
                "status": resp.status_code,
                "success": resp.status_code == 200,
                "attempt": attempt + 1,
                "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3]
            }
            
            try:
                if resp.text.strip():
                    resp_data = resp.json()
                    result["response"] = resp_data
                    
                    # Ödül varsa göster
                    if resp.status_code == 200:
                        if isinstance(resp_data, dict):
                            if "prize" in resp_data:
                                result["prize"] = resp_data["prize"]
                            elif "data" in resp_data and isinstance(resp_data["data"], dict):
                                if "prize" in resp_data["data"]:
                                    result["prize"] = resp_data["data"]["prize"]
                            elif "message" in resp_data:
                                result["message"] = resp_data["message"]
                else:
                    result["response"] = {"raw": "Boş response"}
            except Exception as e:
                result["response"] = {"raw": resp.text[:200] if resp.text else "Boş response", "error": str(e)}
            
            # Eğer 429 (Too Many Requests) veya 500 hatası alındıysa bekle ve dene
            if resp.status_code in [429, 500, 503] and attempt < max_retries - 1:
                wait_time = random.uniform(2, 4)
                print(f"   ⚠️ Spin {i} {resp.status_code} hatası, {wait_time:.1f}s sonra yeniden deneniyor...")
                time.sleep(wait_time)
                continue
            
            return result
            
        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                wait_time = random.uniform(1, 3)
                print(f"   ⚠️ Spin {i} zaman aşımı, {wait_time:.1f}s sonra yeniden deneniyor...")
                time.sleep(wait_time)
                continue
            else:
                return {
                    "index": i,
                    "status": "Timeout",
                    "response": "Zaman aşımı",
                    "success": False,
                    "attempt": attempt + 1
                }
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = random.uniform(1, 3)
                print(f"   ⚠️ Spin {i} hata: {str(e)[:50]}, {wait_time:.1f}s sonra yeniden deneniyor...")
                time.sleep(wait_time)
                continue
            else:
                return {
                    "index": i,
                    "status": "Hata",
                    "response": str(e),
                    "success": False,
                    "attempt": attempt + 1
                }

def test_different_spin_ids(token, base_spin_url):
    """Farklı spin ID'lerini dener"""
    print("\n🔍 Farklı Spin ID'leri test ediliyor...")
    
    # Test edilecek spin ID'leri
    test_ids = [
        "9787e6aa-7e3d-4106-a1c0-2c86b07e3bde",  # Mevcut ID
        "424674c7-5074-48d4-8797-5379ab083d15",  # ApplicationUserID olabilir
        "dd24f96d-d0d2-4a62-935e-e367d5f14da8",  # Başka bir ID
    ]
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept-Encoding": "gzip",
        "User-Agent": "okhttp/4.11.0"
    }
    
    working_ids = []
    
    for test_id in test_ids:
        url = f"{base_url}/api/Loyalty/SpinWin/Spin/{test_id}"
        try:
            resp = requests.get(url, headers=headers, timeout=5, verify=False)
            print(f"\n📡 Test ID: {test_id}")
            print(f"   Status: {resp.status_code}")
            
            if resp.status_code == 200:
                print(f"   ✅ Çalışıyor!")
                working_ids.append(test_id)
                try:
                    data = resp.json()
                    print(f"   Response: {json.dumps(data, indent=2)[:200]}")
                except:
                    pass
            else:
                print(f"   ❌ Çalışmıyor - {resp.status_code}")
        except Exception as e:
            print(f"   ❌ Hata: {e}")
    
    return working_ids

def main():
    global spin_url  # Global değişkeni kullanacağımızı belirt
    
    print("=" * 90)
    print("🎰 SPIN OTOMASYON SİSTEMİ - ÇOKLU İSTEK VERSİYONU")
    print("=" * 90)
    print(f"📌 Spin URL: {spin_url}")
    print("=" * 90)
    
    # Business ID (sabit)
    business_id = "faa8a5e8-2b29-416f-a623-614af87d0e6a"
    print(f"🏢 Business ID: {business_id}")
    
    # Telefon numarası
    phone_number = input("\n📱 Telefon numarasını girin: ")
    formatted_phone = format_phone_number(phone_number)
    print(f"📞 Formatlanmış numara: {formatted_phone}")
    
    # SMS gönder
    sms_sent = send_otp_sms(phone_number, business_id)
    
    if not sms_sent:
        print("❌ SMS gönderilemedi. Program sonlandırılıyor.")
        return
    
    # SMS kodunu al
    sms_code = input("\n📨 Telefonunuza gelen SMS kodunu girin: ")
    
    # Token al
    print("\n🔑 Token alınıyor...")
    token, user_info, application_user_id = verify_otp_and_get_token(phone_number, sms_code, business_id)
    
    if not token:
        print("❌ Token alınamadı. Program sonlandırılıyor.")
        return
    
    print("\n" + "=" * 90)
    print("🔑 TOKEN BİLGİSİ")
    print("=" * 90)
    print(f"📝 Token: {token[:50]}..." if len(token) > 50 else f"📝 Token: {token}")
    print(f"📏 Token uzunluğu: {len(token)} karakter")
    print(f"🆔 Application User ID: {application_user_id if application_user_id else 'Bulunamadı'}")
    print("=" * 90)
    
    # Kalan spin hakkını kontrol et
    print("\n🔍 Kalan spin hakkı kontrol ediliyor...")
    remaining = check_remaining_spins(token, business_id, application_user_id)
    if remaining is not None:
        print(f"✅ Kalan spin hakkı: {remaining}")
        if remaining == 0:
            print("⚠️ Uyarı: Spin hakkınız kalmamış olabilir!")
            devam = input("Yine de devam etmek istiyor musunuz? (e/h): ")
            if devam.lower() != 'e':
                return
    else:
        print("⚠️ Spin hakkı bilgisi alınamadı")
    
    # Farklı spin ID'lerini test et (opsiyonel)
    test_ids = input("\n🔍 Farklı spin ID'lerini test etmek ister misiniz? (e/h): ").lower() == 'e'
    if test_ids:
        working_ids = test_different_spin_ids(token, spin_url)
        if working_ids:
            print(f"\n✅ Çalışan spin ID'leri: {working_ids}")
            use_new_id = input("Bu ID'lerden birini kullanmak ister misiniz? (e/h): ").lower() == 'e'
            if use_new_id and working_ids:
                spin_url = f"{base_url}/api/Loyalty/SpinWin/Spin/{working_ids[0]}"
                print(f"📌 Yeni spin URL: {spin_url}")
    
    # Deneme sayısını al
    while True:
        try:
            n = int(input("\n🎲 Kaç spin denemesi yapılsın? "))
            if n <= 0:
                print("📌 Lütfen pozitif bir sayı girin!")
            else:
                break
        except ValueError:
            print("📌 Lütfen geçerli bir sayı girin!")
    
    # Thread sayısını al
    while True:
        try:
            thread_count = int(input("⚡ Kaç thread kullanılsın? (önerilen: 2-3): "))
            if thread_count <= 0:
                print("📌 Lütfen pozitif bir sayı girin!")
            else:
                break
        except ValueError:
            print("📌 Lütfen geçerli bir sayı girin!")
    
    print(f"\n🚀 {n} spin isteği {thread_count} thread ile gönderilecek...")
    print("-" * 90)
    
    # Thread pool ile istekleri gönder
    all_results = []
    total_success = 0
    total_fail = 0
    prizes = []
    
    start_time = time.time()
    
    with ThreadPoolExecutor(max_workers=thread_count) as executor:
        futures = [executor.submit(send_spin_request_with_retry, i+1, token, spin_url) for i in range(n)]
        
        for future in as_completed(futures):
            result = future.result()
            all_results.append(result)
            
            if result["success"]:
                total_success += 1
                status_symbol = "✅"
                
                if "prize" in result:
                    prize = result["prize"]
                    prizes.append(prize)
                    print(f"{status_symbol} Spin {result['index']}/{n} - {result['status']} - 🏆 Kazanç: {prize} - [{result['timestamp']}]")
                else:
                    print(f"{status_symbol} Spin {result['index']}/{n} - {result['status']} - [{result['timestamp']}]")
            else:
                total_fail += 1
                status_symbol = "❌"
                error_msg = ""
                if "response" in result and isinstance(result['response'], dict):
                    if 'raw' in result['response'] and result['response']['raw']:
                        error_msg = f" - {result['response']['raw']}"
                print(f"{status_symbol} Spin {result['index']}/{n} - {result['status']}{error_msg} - [{result['timestamp']}]")
    
    end_time = time.time()
    total_time = end_time - start_time
    
    # Sonuçları özetle
    print("\n" + "=" * 90)
    print("📊 SONUÇLAR ÖZETİ")
    print("=" * 90)
    print(f"👤 Kullanıcı: {user_info.get('firstname', '')} {user_info.get('lastname', '')}")
    print(f"📧 Email: {user_info.get('email', '')}")
    print(f"📱 Telefon: {formatted_phone}")
    print(f"🆔 Application User ID: {application_user_id if application_user_id else 'Bulunamadı'}")
    print(f"📊 Toplam spin: {n}")
    print(f"✅ Başarılı: {total_success}")
    print(f"❌ Başarısız: {total_fail}")
    print(f"📈 Başarı oranı: {(total_success/n)*100:.2f}%")
    print(f"⏱️  Geçen süre: {total_time:.2f} saniye")
    print(f"⚡ Saniye başına spin: {n/total_time:.2f}")
    
    # Başarısızlık analizi
    if total_fail > 0:
        print("\n🔍 BAŞARISIZLIK ANALİZİ")
        print("-" * 90)
        fail_codes = {}
        for r in all_results:
            if not r["success"]:
                code = r.get("status", "Bilinmiyor")
                fail_codes[code] = fail_codes.get(code, 0) + 1
        
        for code, count in fail_codes.items():
            print(f"   • {code}: {count} kez")
    
    # Kazanç istatistikleri
    if prizes:
        print("\n" + "=" * 90)
        print("🏆 KAZANÇ İSTATİSTİKLERİ")
        print("=" * 90)
        
        prize_count = {}
        for prize in prizes:
            prize_count[prize] = prize_count.get(prize, 0) + 1
        
        print("\n📊 Kazanç dağılımı:")
        for prize, count in sorted(prize_count.items(), key=lambda x: x[1], reverse=True):
            yuzde = (count / len(prizes)) * 100
            print(f"   • {prize}: {count} kez (%{yuzde:.1f})")
    
    # Sonuçları dosyaya kaydet
    try:
        filename = f"spin_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(filename, "w", encoding="utf-8") as f:
            # Response'ları string'e çevir
            save_results = []
            for r in all_results:
                save_r = r.copy()
                if "response" in save_r and not isinstance(save_r["response"], str):
                    save_r["response"] = str(save_r["response"])
                save_results.append(save_r)
            json.dump(save_results, f, ensure_ascii=False, indent=2)
        print(f"\n💾 Sonuçlar {filename} dosyasına kaydedildi.")
    except Exception as e:
        print(f"❌ Dosya kaydetme hatası: {e}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ Program kullanıcı tarafından durduruldu.")
    except Exception as e:
        print(f"\n❌ Beklenmeyen hata: {str(e)}")
        import traceback
        traceback.print_exc()