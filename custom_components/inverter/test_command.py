import os
import time

PORT = "/dev/ttyUSB0"
BAUD = 2400
COMMAND = b"HGEN\r"


def hex_dump(data):
    return " ".join(f"{b:02X}" for b in data)


print("=" * 60)
print("Lexron HGEN Energy Generation Test")
print("=" * 60)

print(f"Port    : {PORT}")
print(f"Baud    : {BAUD}")
print(f"TX ASCII: {COMMAND!r}")
print(f"TX HEX  : {hex_dump(COMMAND)}")
print(f"TX LEN  : {len(COMMAND)} byte")

os.system(
    f"stty -F {PORT} {BAUD} "
    f"raw -echo -echoe -echok "
    f"-ixon -ixoff -crtscts"
)

fd = None

try:
    fd = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)

    # Önce RX buffer'ını temizle
    try:
        while True:
            data = os.read(fd, 4096)
            if not data:
                break
    except BlockingIOError:
        pass

    # Komutu gönder
    written = os.write(fd, COMMAND)

    print(f"\nOS WRITE: {written}/{len(COMMAND)} byte")

    # Cevabı bekle
    response = bytearray()
    start = time.time()

    while time.time() - start < 3.0:
        try:
            chunk = os.read(fd, 4096)

            if chunk:
                response.extend(chunk)

                print(
                    f"RX CHUNK : "
                    f"{hex_dump(chunk)} "
                    f"({len(chunk)} byte)"
                )

                # Üretici cevabında CR bulunuyor
                if b"\r" in response:
                    break

        except BlockingIOError:
            pass

        time.sleep(0.01)

    print("\n" + "=" * 60)
    print("SONUÇ")
    print("=" * 60)

    print(f"RX LENGTH : {len(response)} byte")

    if response:
        print(f"RX HEX    : {hex_dump(response)}")
        print(f"RX ASCII  : {bytes(response)!r}")

        try:
            raw_text = bytes(response).decode("ascii", errors="replace").strip()
            print(f"RX TEXT   : {raw_text}")

            # HGEN Yanıtını Ayrıştırma Testi
            clean_text = raw_text.lstrip("(")
            tokens = clean_text.split(" ")
            print("\n--- AYRIŞTIRILMIŞ HGEN VERİLERİ ---")
            if len(tokens) >= 6:
                print(f"Sistem Tarihi (Y/M/D) : {tokens[0]}")
                print(f"Sistem Saati (HH:MM)  : {tokens[1]}")
                print(f"Günlük Üretim (kWh)   : {tokens[2]}")
                print(f"Aylık Üretim (kWh)    : {tokens[3]}")
                print(f"Yıllık Üretim (kWh)   : {tokens[4]}")
                print(f"Toplam Üretim (kWh)   : {tokens[5]}")
            else:
                print("Token sayısı beklenenden az geldi:", tokens)
        except Exception as err:
            print(f"Ayrıştırma Hatası: {err}")

    else:
        print("RX HEX    : <BOŞ>")
        print("RX ASCII  : b''")

finally:
    if fd is not None:
        os.close(fd)
