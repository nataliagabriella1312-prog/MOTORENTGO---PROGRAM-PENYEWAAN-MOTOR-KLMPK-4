# =====================================================================
#  MOTORENTGO - PROGRAM PENYEWAAN MOTOR
# =====================================================================
import json
import os
import hashlib
import getpass
import sys
import datetime

# ---------------------------------------------------------------------
# DATA TETAP
# ---------------------------------------------------------------------
NAMA_TOKO = "Motorentgo"
FILE_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "database_motorentgo.json")
KATEGORI = ("Matic", "Kopling", "Manual")
MEREK = ("Yamaha", "Honda", "Suzuki")
SATUAN = ("Jam", "Hari", "Minggu")
JENIS_HARI = ("Weekday", "Weekend")
JAMINAN = ("KTP", "KTM")

BATAS = {"Jam": 24, "Hari": 30, "Minggu": 12}      # batas maksimal lama sewa
DENDA = {"Jam": 20, "Hari": 30, "Minggu": 50}      # % denda per satuan terlambat
DISKON_MEMBER = 20                                 # % diskon pelanggan langganan
TAMBAHAN_WEEKEND = 25000                           # Rp tambahan tarif weekend (per jam / per hari)
HARI_WEEKDAY = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat")
HARI_INDO = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
FORMAT_WAKTU = "%Y-%m-%d %H:%M"                    # format penyimpanan tanggal di database

# list 2 dimensi: [kategori, merek, tipe, tarif/jam, tarif/hari, tarif/minggu, jumlah unit]
KATALOG_AWAL = []
# ---------------------------------------------------------------------
# DATA GLOBAL (dictionary)
# ---------------------------------------------------------------------
data_motor = {}
data_sewa = {}
data_pelanggan = {}
data_admin = {}
nomor_motor = 0
nomor_sewa = 0

rupiah = lambda n: "Rp" + f"{n:,}".replace(",", ".")
# =====================================================================
# DATABASE JSON
# =====================================================================
def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def simpan_database():
    isi = {"nomor_motor": nomor_motor, "nomor_sewa": nomor_sewa,
           "motor": data_motor, "sewa": data_sewa,
           "pelanggan": data_pelanggan, "admin": data_admin}
    sementara = FILE_DB + ".tmp"
    with open(sementara, "w", encoding="utf-8") as f:
        json.dump(isi, f, indent=2, ensure_ascii=False)
    os.replace(sementara, FILE_DB)

def buat_admin_awal():
    print("\n=== BUAT AKUN ADMIN ===")
    print("Belum ada akun admin. Silakan buat akun admin Anda sekarang.")
    username = input_teks("  Username baru: ")
    while True:
        password = input_sandi("  Password (bebas): ")
        if password == "":
            print("  ! Password tidak boleh kosong.")
            continue
        ulang = input_sandi("  Ulangi password: ")
        if password != ulang:
            print("  ! Konfirmasi password tidak sama.")
            continue
        break
    data_admin[username] = hash_password(password)
    simpan_database()
    print(f"\nAkun admin '{username}' berhasil dibuat dan disimpan.")
    print("Silakan login memakai akun tersebut.")

def migrasi_data():
    # status motor hanya boleh "Tersedia" / "Disewa" (mis. "Tersedia 2 unit" -> "Tersedia")
    for m in data_motor.values():
        if str(m.get("status", "")).startswith("Tersedia"):
            m["status"] = "Tersedia"
    # akun admin yang password-nya rusak (bukan teks hash) dibuang
    for nama in list(data_admin.keys()):
        if not isinstance(data_admin[nama], str) or data_admin[nama] == "":
            print(f"Akun '{nama}' rusak (password tidak valid), akun dihapus.")
            del data_admin[nama]
    for t in data_sewa.values():
        t.setdefault("nik", t.get("no_jaminan", "-"))
        t.setdefault("tgl_lahir", "-")
        t.setdefault("hari", "-")
        t.setdefault("hari_mulai", "-")
        t.setdefault("diskon", 0)
        t.setdefault("member", False)
        t.setdefault("tgl_datang", "-")
        t.setdefault("tgl_kembali", "-")

def muat_database():
    global data_motor, data_sewa, data_pelanggan, data_admin
    global nomor_motor, nomor_sewa
    if not os.path.exists(FILE_DB):
        print("Database belum ada, membuat database baru dengan data contoh...")
        isi_data_contoh()
        simpan_database()
        buat_admin_awal()
        return
    try:
        with open(FILE_DB, "r", encoding="utf-8") as f:
            isi = json.load(f)
    except json.JSONDecodeError as e:
        print("\nFile database tidak bisa dibaca (format JSON salah).")
        print(f"  File   : {FILE_DB}")
        print(f"  Lokasi : baris {e.lineno}, kolom {e.colno} ({e.msg})")
        print("  Biasanya karena kurang koma, kurung, atau tanda kutip setelah diedit manual.")
        print("  Periksa baris itu DAN baris sebelumnya (sering kurang koma di akhir baris sebelumnya).")
        sys.exit(1)
    data_motor = {}
    for kunci, nilai in isi["motor"].items():
        data_motor[int(kunci)] = nilai
    data_sewa = {}
    for kunci, nilai in isi["sewa"].items():
        data_sewa[int(kunci)] = nilai
    data_pelanggan = isi.get("pelanggan", {})
    data_admin = isi.get("admin", {})
    nomor_motor = isi["nomor_motor"]
    nomor_sewa = isi["nomor_sewa"]
    migrasi_data()
    # Buang akun bawaan lama (admin / admin123) dari versi sebelumnya,
    # supaya pengguna membuat akunnya sendiri.
    if data_admin.get("admin") == hash_password("admin123"):
        del data_admin["admin"]
    simpan_database()
    print(f"Database dimuat: {len(data_motor)} motor, {len(data_pelanggan)} "
          f"pelanggan, {len(data_sewa)} transaksi.")
    if len(data_admin) == 0:
        buat_admin_awal()
# =====================================================================
# FUNGSI BANTU INPUT
# =====================================================================
def input_angka(pesan, minimum=1, maksimum=1000000000, default=None):
    while True:
        teks = input(pesan).strip()
        if teks == "" and default is not None:
            return default
        # isdecimal(): hanya angka 0-9 (tanpa huruf, spasi, atau tanda minus)
        if not teks.isdecimal() or len(teks) > 12:
            print("  ! Masukkan angka bulat yang wajar.")
            continue
        angka = int(teks)
        if angka < minimum or angka > maksimum:
            print(f"  ! Angka harus antara {minimum} dan {maksimum}.")
        else:
            return angka

def input_teks(pesan, default=None):
    while True:
        teks = input(pesan).strip()
        if teks != "":
            return teks
        elif default is not None:
            return default
        print("  ! Tidak boleh kosong.")

def input_pilihan(pesan, pilihan, default=None):
    while True:
        teks = input_teks(pesan, default)
        for p in pilihan:
            if teks.lower() == p.lower():        # tidak peduli huruf besar/kecil
                return p
        print("  ! Pilihan: " + " / ".join(pilihan))

def input_hp(pesan, default=None):
    while True:
        hp = input_teks(pesan, default)
        if hp.isdecimal() and hp.startswith("08") and 10 <= len(hp) <= 13:
            return hp
        print("  ! No. telepon tidak valid (contoh: 081234567890).")

def input_nik(pesan):
    while True:
        nik = input(pesan).strip()
        if nik.isdecimal() and len(nik) == 16:
            return nik
        print("  ! NIK harus 16 digit angka.")

def input_sandi(pesan):
    if not sys.stdin.isatty():
        return getpass.getpass(pesan)
    hasil = ""
    print(pesan, end="", flush=True)                        
    while True:
            ch = sys.stdin.read(1)
            if ch in ("\r", "\n", ""):
                print()
                return hasil
            if ch in ("\x7f", "\b"):
                if hasil:
                    hasil = hasil[:-1]
                    print("\b \b", end="", flush=True)
            elif ch >= " ":
                hasil += ch
                print("*", end="", flush=True)

def rapikan_tanggal(teks):
    bagian = teks.replace("/", "-").split("-")
    if len(bagian) != 3:
        return None
    for b in bagian:
        if not b.isdecimal() or len(b) > 4:
            return None
    hari = int(bagian[0])
    bulan = int(bagian[1])
    tahun = int(bagian[2])
    if bulan < 1 or bulan > 12 or tahun < 1900:
        return None
    jumlah_hari = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if (tahun % 4 == 0 and tahun % 100 != 0) or tahun % 400 == 0:
        jumlah_hari[1] = 29                      # tahun kabisat
    if hari < 1 or hari > jumlah_hari[bulan - 1]:
        return None
    sekarang = datetime.date.today()
    if (tahun, bulan, hari) > (sekarang.year, sekarang.month, sekarang.day):
        return None                              # tanggal lahir tidak boleh di masa depan
    return f"{hari:02d}-{bulan:02d}-{tahun}"

def input_tanggal(pesan, default=None):
    while True:
        hasil = rapikan_tanggal(input_teks(pesan, default))
        if hasil is not None:
            return hasil
        print("  ! Tanggal tidak valid. Format DD-MM-YYYY (contoh: 17-08-2003).")

def pilih_nomor(opsi):
    for i in range(len(opsi)):
        print(f"   {i + 1}. {opsi[i]}")
    print("   0. Batalkan")
    return input_angka("   Pilihan Anda: ", 0, len(opsi))

def konfirmasi(pesan):
    jawab = input("  " + pesan + " (y/n): ").strip().lower()
    return jawab == "y" or jawab == "ya"

def admin(teks):
    print("\n[Admin] " + teks)

def baris(label, nilai, lebar=18):
    print(f"  {label:<{lebar}}: {nilai}")

def banner():
    for i in range(1, 4):
        print(" " * (24 - i), end="")
        for j in range(i):
            print("* ", end="")
        print()
    print("=" * 56)
    print(f"  SELAMAT DATANG DI TOKO PENYEWAAN MOTOR {NAMA_TOKO.upper()}")
    print("  Sewa motor mudah, cepat, dan terpercaya")
    print("=" * 56)

def teks_denda():
    return (f"Terlambat dikenai denda {DENDA['Jam']}% per jam, "
            f"{DENDA['Hari']}% per hari, {DENDA['Minggu']}% per minggu")
# ---------------------------------------------------------------------
# TANGGAL DATANG & BATAS PENGEMBALIAN
# ---------------------------------------------------------------------
def waktu_sekarang():
    return datetime.datetime.now().replace(second=0, microsecond=0)

def hitung_waktu_kembali(waktu_datang, satuan, jumlah):
    if satuan == "Jam":
        return waktu_datang + datetime.timedelta(hours=jumlah)
    elif satuan == "Hari":
        return waktu_datang + datetime.timedelta(days=jumlah)
    else:
        return waktu_datang + datetime.timedelta(weeks=jumlah)

def baca_waktu(teks):
    try:
        return datetime.datetime.strptime(teks, FORMAT_WAKTU)
    except (ValueError, TypeError):
        return None                                  # data lama / tidak ada tanggal

def teks_waktu(waktu):
    if waktu is None:
        return "-"
    return f"{HARI_INDO[waktu.weekday()]}, {waktu:%d-%m-%Y} pukul {waktu:%H:%M}"

def hitung_telat(t):
    """Keterlambatan dalam satuan sewa (dibulatkan ke atas); None jika tanggal tidak ada."""
    kembali = baca_waktu(t.get("tgl_kembali"))
    if kembali is None:
        return None
    detik = int((datetime.datetime.now() - kembali).total_seconds())
    if detik <= 0:
        return 0
    detik_per_satuan = {"Jam": 3600, "Hari": 86400, "Minggu": 604800}[t["satuan"]]
    return -(-detik // detik_per_satuan)
# =====================================================================
# LOGIN & LOGOUT
# =====================================================================
def login():
    print("\n=== LOGIN ADMIN ===")
    for percobaan in range(3):
        username = input("  Username: ").strip()
        password = input_sandi("  Password: ")
        if username in data_admin and data_admin[username] == hash_password(password):
            print(f"\nLogin berhasil. Selamat bekerja, {username}!")
            return username
        sisa = 2 - percobaan
        print("  ! Username atau password salah."
              + (f" Sisa percobaan: {sisa}" if sisa > 0 else ""))
    print("Terlalu banyak percobaan gagal.")
    return None

def ganti_password(username):
    print("\n-- Ganti Password --")
    lama = input_sandi("  Password lama: ")
    if data_admin[username] != hash_password(lama):
        print("  ! Password lama salah.")
        return
    baru = input_sandi("  Password baru (bebas): ")
    if baru == "":
        print("  ! Password tidak boleh kosong.")
        return
    ulang = input_sandi("  Ulangi password baru: ")
    if baru != ulang:
        print("  ! Konfirmasi password tidak sama.")
        return
    data_admin[username] = hash_password(baru)
    simpan_database()
    print("Password berhasil diganti.")
# =====================================================================
# DATA MOTOR
# =====================================================================
def simpan_motor(kategori, merek, tipe, plat, jam, hari, minggu):
    global nomor_motor
    nomor_motor += 1
    data_motor[nomor_motor] = {
        "id": nomor_motor, "kategori": kategori, "merek": merek, "tipe": tipe,
        "plat": plat, "tarif_jam": jam, "tarif_hari": hari,
        "tarif_minggu": minggu, "status": "Tersedia",
    }
    return nomor_motor

def isi_data_contoh():
    for b in KATALOG_AWAL:
        for unit in range(b[6]):
            plat = "M " + str(1001 + len(data_motor)) + " MG"
            simpan_motor(b[0], b[1], b[2], plat, b[3], b[4], b[5])

def plat_sudah_ada(plat, kecuali_id=0):
    plat_terdaftar = set()
    for m in data_motor.values():
        if m["id"] != kecuali_id:
            plat_terdaftar.add(m["plat"])
    return plat in plat_terdaftar

def tarif_satuan(motor, satuan):
    if satuan == "Jam":
        return motor["tarif_jam"]
    elif satuan == "Hari":
        return motor["tarif_hari"]
    else:
        return motor["tarif_minggu"]

def merek_tersedia_set(kategori):
    hasil = set()
    for m in data_motor.values():
        if m["kategori"] == kategori and m["status"] == "Tersedia":
            hasil.add(m["merek"])
    return hasil

def kelompok_tipe(kategori, merek):
    """Kelompokkan motor tersedia berdasarkan tipe -> {tipe: [motor, ...]}"""
    grup = {}
    for m in data_motor.values():
        if (m["kategori"] == kategori and m["merek"] == merek
                and m["status"] == "Tersedia"):
            grup.setdefault(m["tipe"], []).append(m)
    return grup

def hitung_unit(kategori, merek, tipe):
    """Hitung (unit tersedia, total unit) untuk satu tipe motor"""
    tersedia = 0
    total = 0
    for m in data_motor.values():
        if m["kategori"] == kategori and m["merek"] == merek and m["tipe"] == tipe:
            total += 1
            if m["status"] == "Tersedia":
                tersedia += 1
    return tersedia, total

def tampil_motor(daftar):
    if len(daftar) == 0:
        print("Data motor tidak ditemukan.")
        return False
    # unit satu tipe ditampilkan berurutan (urut berdasarkan ID unit pertama tipe itu)
    urutan = {}
    for m in data_motor.values():
        kunci = (m["kategori"], m["merek"], m["tipe"])
        if kunci not in urutan or m["id"] < urutan[kunci]:
            urutan[kunci] = m["id"]
    daftar = sorted(daftar, key=lambda m: (urutan[(m["kategori"], m["merek"], m["tipe"])], m["id"]))
    print("-" * 105)
    print(f"{'ID':<4}{'Kategori':<9}{'Merek':<8}{'Tipe':<16}{'Plat':<13}"
          f"{'/Jam':<10}{'/Hari':<11}{'/Minggu':<13}{'Status':<10}Sisa unit")
    print("-" * 105)
    for m in daftar:
        tersedia, total = hitung_unit(m["kategori"], m["merek"], m["tipe"])
        print(f"{m['id']:<4}{m['kategori']:<9}{m['merek']:<8}{m['tipe']:<16}"
              f"{m['plat']:<13}{rupiah(m['tarif_jam']):<10}"
              f"{rupiah(m['tarif_hari']):<11}{rupiah(m['tarif_minggu']):<13}"
              f"{m['status']:<10}{tersedia} dari {total}")
    print("-" * 105)
    return True
# =====================================================================
# DATA PELANGGAN
# =====================================================================
def registrasi_pelanggan(nik=None):
    if nik is None:
        nik = input_nik("  NIK (16 digit): ")
    else:
        print(f"  NIK: {nik}")
    if nik in data_pelanggan:
        p = data_pelanggan[nik]
        print(f"  NIK ini sudah terdaftar atas nama {p['nama']}, "
              "berarti Kakak sudah berlangganan.")
        return p, True
    nama = input_teks("  Nama lengkap: ")
    hp = input_hp("  No. telepon: ")
    tgl = input_tanggal("  Tanggal lahir (DD-MM-YYYY): ")
    alamat = input_teks("  Alamat rumah: ")
    p = {"nik": nik, "nama": nama, "hp": hp, "tgl_lahir": tgl, "alamat": alamat}
    data_pelanggan[nik] = p
    simpan_database()
    print("\n  Registrasi berhasil. Terima kasih sudah bergabung!")
    print(f"  Diskon member {DISKON_MEMBER}% berlaku mulai transaksi berikutnya.")
    return p, False

def tampil_pelanggan(daftar):
    if len(daftar) == 0:
        print("Data pelanggan tidak ditemukan.")
        return False
    print("-" * 100)
    print(f"{'NIK':<18}{'Nama':<22}{'No. Telepon':<15}{'Tgl Lahir':<12}Alamat")
    print("-" * 100)
    for p in daftar:
        print(f"{p['nik']:<18}{p['nama']:<22}{p['hp']:<15}{p['tgl_lahir']:<12}{p['alamat']}")
    print("-" * 100)
    return True

def cari_pelanggan():
    kata = input_teks("  Kata kunci (NIK/nama/no. telepon): ").lower()
    hasil = []
    for p in data_pelanggan.values():
        if kata in (p["nik"] + " " + p["nama"] + " " + p["hp"]).lower():
            hasil.append(p)
    tampil_pelanggan(hasil)

def pelanggan_punya_sewa_berjalan(nik):
    for t in data_sewa.values():
        if t["nik"] == nik and t["status"] == "Berjalan":
            return True
    return False

def ubah_pelanggan():
    if not tampil_pelanggan(list(data_pelanggan.values())):
        return
    nik = input_nik("\nNIK pelanggan yang diubah: ")
    if nik not in data_pelanggan:
        print("  ! Pelanggan dengan NIK tersebut tidak ditemukan.")
        return
    p = data_pelanggan[nik]
    print("(Tekan Enter untuk mempertahankan nilai lama)")
    p["nama"] = input_teks(f"  Nama [{p['nama']}]: ", p["nama"])
    p["hp"] = input_hp(f"  No. telepon [{p['hp']}]: ", p["hp"])
    p["tgl_lahir"] = input_tanggal(f"  Tanggal lahir [{p['tgl_lahir']}]: ", p["tgl_lahir"])
    p["alamat"] = input_teks(f"  Alamat [{p['alamat']}]: ", p["alamat"])
    for t in data_sewa.values():                 # sinkronkan transaksi yang masih berjalan
        if t["nik"] == nik and t["status"] == "Berjalan":
            t.update({"nama": p["nama"], "hp": p["hp"], "tgl_lahir": p["tgl_lahir"]})
    simpan_database()
    print("Data pelanggan berhasil diperbarui.")

def hapus_pelanggan():
    if not tampil_pelanggan(list(data_pelanggan.values())):
        return
    nik = input_nik("\nNIK pelanggan yang dihapus: ")
    if nik not in data_pelanggan:
        print("  ! Pelanggan dengan NIK tersebut tidak ditemukan.")
    elif pelanggan_punya_sewa_berjalan(nik):
        print("Pelanggan masih punya sewa berjalan, tidak dapat dihapus.")
    elif konfirmasi(f"Hapus pelanggan {data_pelanggan[nik]['nama']}?"):
        del data_pelanggan[nik]
        simpan_database()
        print("Pelanggan berhasil dihapus.")

def menu_pelanggan():
    while True:
        print("\n=== KELOLA DATA PELANGGAN ===")
        print(" 1. Lihat semua pelanggan")
        print(" 2. Cari pelanggan")
        print(" 3. Ubah data pelanggan")
        print(" 4. Hapus pelanggan")
        print(" 0. Kembali")
        pilihan = input("Pilih menu: ").strip()
        if pilihan == "1":
            tampil_pelanggan(list(data_pelanggan.values()))
        elif pilihan == "2":
            cari_pelanggan()
        elif pilihan == "3":
            ubah_pelanggan()
        elif pilihan == "4":
            hapus_pelanggan()
        elif pilihan == "0":
            break
        else:
            print("Pilihan tidak valid.")
# =====================================================================
# HARGA
# =====================================================================
def hitung_harga_sewa(motor, satuan, jenis_hari):
    harga = tarif_satuan(motor, satuan)          # weekday = tarif di database
    if jenis_hari == "Weekend":
        harga = harga + TAMBAHAN_WEEKEND         # weekend = tarif database + Rp25.000
    return harga

def teks_hari_sewa(hari_mulai, jumlah, satuan):
    if hari_mulai not in HARI_WEEKDAY:
        return ""
    if satuan == "Hari" and jumlah > 1:
        akhir = HARI_WEEKDAY[HARI_WEEKDAY.index(hari_mulai) + jumlah - 1]
        return hari_mulai + " - " + akhir
    return hari_mulai

def teks_jenis_hari(jenis_hari, hari_mulai, jumlah, satuan):
    if jenis_hari == "Weekday":
        rentang = teks_hari_sewa(hari_mulai, jumlah, satuan)
        return "Weekday (" + rentang + ")" if rentang else "Weekday"
    if jenis_hari == "Weekend":
        return "Weekend"
    return ""

def pilih_hari_weekday(satuan, jumlah):
    if satuan == "Hari":
        banyak = len(HARI_WEEKDAY) - jumlah + 1   # hari mulai yang masih muat sampai Jumat
        daftar = list(HARI_WEEKDAY[:banyak])
        admin(f"Untuk sewa {jumlah} hari, Kakak mau mulai di hari apa?")
    else:
        daftar = list(HARI_WEEKDAY)
        admin("Sewanya mau di hari apa, Kak?")
    tampilan = []
    for h in daftar:
        tampilan.append(teks_hari_sewa(h, jumlah, satuan))
    nomor = pilih_nomor(tampilan)
    if nomor == 0:
        return None
    return daftar[nomor - 1]

def hitung_biaya(harga, jumlah, member):
    total = harga * jumlah
    diskon = total * DISKON_MEMBER // 100 if member else 0
    return total, diskon, total - diskon

def total_bayar(t):
    return t["total"] - t.get("diskon", 0) + t["denda"]
# =====================================================================
# ALUR UTAMA: LAYANI PELANGGAN
# =====================================================================
def layani_pelanggan():
    print("\n" + "-" * 56)
    print(f"  Selamat datang di {NAMA_TOKO}!")
    print("-" * 56)

    # 1) Data diri: sudah pernah daftar atau belum
    admin("Halo Kak! Apakah Kakak sudah pernah daftar/berlangganan di sini?")
    nomor = pilih_nomor(["Sudah pernah daftar (langganan)", "Belum pernah daftar"])
    if nomor == 0:
        print("Dibatalkan.")
        return
    if nomor == 1:
        nik = input_nik("  Masukkan NIK Kakak: ")
        if nik in data_pelanggan:
            pelanggan = data_pelanggan[nik]
            member = True
            admin(f"Selamat datang kembali, {pelanggan['nama']}! "
                  f"Kakak mendapat diskon member {DISKON_MEMBER}%.")
        else:
            admin("Mohon maaf, NIK Kakak belum terdaftar.")
            if not konfirmasi("Daftar sekarang?"):
                print("Dibatalkan.")
                return
            pelanggan, member = registrasi_pelanggan(nik)
    else:
        pelanggan, member = registrasi_pelanggan()

    # 2) Kategori
    admin("Mau sewa motor apa hari ini?")
    nomor = pilih_nomor(list(KATEGORI))
    if nomor == 0:
        print("Dibatalkan.")
        return
    kategori = KATEGORI[nomor - 1]

    # 3) Merek: semua merek yang ada di database untuk kategori ini;
    #    merek yang semua unitnya sedang disewa tetap tampil dengan keterangan
    ada = merek_tersedia_set(kategori)
    daftar_merek = []
    for m in MEREK:
        for x in data_motor.values():
            if x["kategori"] == kategori and x["merek"] == m:
                daftar_merek.append(m)
                break
    if len(daftar_merek) == 0:
        print(f"\nMohon maaf, belum ada motor {kategori}.")
        return
    tampilan_merek = []
    for m in daftar_merek:
        if m in ada:
            tampilan_merek.append(m)
        else:
            tampilan_merek.append(f"{m} (semua unit sedang disewa)")
    while True:
        admin(f"Motor {kategori} ya. Untuk mereknya mau yang mana?")
        nomor = pilih_nomor(tampilan_merek)
        if nomor == 0:
            print("Dibatalkan.")
            return
        merek = daftar_merek[nomor - 1]
        if merek in ada:
            break
        print(f"\n  Mohon maaf, semua unit {merek} {kategori} sedang disewa. "
              "Silakan pilih merek lain.")

    # 4) Pilih motor: tipe + plat nomor + tarif, langsung dari data motor di database
    grup = kelompok_tipe(kategori, merek)
    daftar_tipe = sorted(grup.keys())
    tampilan = []
    for tipe in daftar_tipe:
        m = grup[tipe][0]
        tampilan.append(f"{tipe:<16}{rupiah(m['tarif_jam'])}/jam  "
                        f"{rupiah(m['tarif_hari'])}/hari  "
                        f"{rupiah(m['tarif_minggu'])}/minggu  "
                        f"(tersedia {len(grup[tipe])} unit)")
    admin(f"{merek} {kategori}, mau tipe yang mana?")
    print(f"   (tarif weekday; weekend +{rupiah(TAMBAHAN_WEEKEND)})")
    nomor = pilih_nomor(tampilan)
    if nomor == 0:
        print("Dibatalkan.")
        return
    daftar_unit = sorted(grup[daftar_tipe[nomor - 1]], key=lambda m: m["plat"])
    if len(daftar_unit) == 1:
        motor = daftar_unit[0]
    else:
        admin("Untuk plat nomornya mau yang mana?")
        nomor = pilih_nomor([m["plat"] for m in daftar_unit])
        if nomor == 0:
            print("Dibatalkan.")
            return
        motor = daftar_unit[nomor - 1]

    # 5) Lama sewa
    admin("Mau menyewa berapa lama? Per jam, per hari, atau mingguan?")
    nomor = pilih_nomor(list(SATUAN))
    if nomor == 0:
        print("Dibatalkan.")
        return
    satuan = SATUAN[nomor - 1]
    jumlah = input_angka(f"  Berapa {satuan.lower()} (1-{BATAS[satuan]}): ",
                         1, BATAS[satuan])

    # 6) Weekday / weekend (untuk sewa mingguan tidak dibedakan)
    jenis_hari = "-"
    hari_mulai = "-"
    if satuan != "Minggu":
        while True:
            admin("Sewanya di hari biasa (weekday) atau akhir pekan (weekend)?")
            nomor = pilih_nomor(["Weekday (Senin - Jumat)",
                                 "Weekend (Sabtu - Minggu)"])
            if nomor == 0:
                print("Dibatalkan.")
                return
            jenis_hari = JENIS_HARI[nomor - 1]
            if (jenis_hari == "Weekday" and satuan == "Hari"
                    and jumlah > len(HARI_WEEKDAY)):
                print(f"\n  Weekday hanya Senin - Jumat (maksimal {len(HARI_WEEKDAY)} hari).")
                print(f"  Sewa {jumlah} hari tidak muat di weekday; "
                      "silakan pilih weekend atau batalkan lalu kurangi lama sewa.")
                continue
            break
        # Kalau weekday: tanya hari apa saja sesuai lama sewa
        if jenis_hari == "Weekday":
            hari_mulai = pilih_hari_weekday(satuan, jumlah)
            if hari_mulai is None:
                print("Dibatalkan.")
                return

    # 7) Harga sewa & total biaya
    tampilkan_ketentuan(motor, satuan, jumlah, jenis_hari, hari_mulai, member)
    if not konfirmasi("Admin: Apakah Kakak setuju dengan harga & ketentuan di atas?"):
        print("Dibatalkan.")
        return

    # 8) Jaminan
    admin("Untuk jaminannya, Kakak bisa kasih KTP atau KTM (asli) ya.")
    nomor = pilih_nomor(list(JAMINAN))
    if nomor == 0:
        print("Dibatalkan.")
        return
    jaminan = JAMINAN[nomor - 1]

    # 9) Ringkasan & fiksasi
    harga = hitung_harga_sewa(motor, satuan, jenis_hari)
    total, diskon, total_biaya = hitung_biaya(harga, jumlah, member)
    ket_hari = teks_jenis_hari(jenis_hari, hari_mulai, jumlah, satuan)
    waktu_datang = waktu_sekarang()
    waktu_kembali = hitung_waktu_kembali(waktu_datang, satuan, jumlah)
    print("\n  --- RINGKASAN PESANAN ---")
    baris("Nama", pelanggan["nama"])
    baris("No. Telepon", pelanggan["hp"])
    baris("Motor", f"{motor['merek']} {motor['tipe']} ({motor['kategori']})")
    baris("Plat nomor", motor["plat"])
    baris("Lama sewa", f"{jumlah} {satuan}" + (f" - {ket_hari}" if ket_hari else ""))
    baris("Tanggal datang", teks_waktu(waktu_datang))
    baris("Batas kembali", teks_waktu(waktu_kembali))
    baris("Harga sewa", f"{rupiah(harga)} / {satuan.lower()}")
    if member:
        baris(f"Diskon {DISKON_MEMBER}%", "-" + rupiah(diskon))
    baris("Total biaya", rupiah(total_biaya))
    if not konfirmasi("Admin: Data sudah benar, kita fiksasi sekarang?"):
        print("Dibatalkan.")
        return

    id_sewa = simpan_transaksi(pelanggan, motor, jaminan, satuan, jumlah,
                               jenis_hari, hari_mulai, member,
                               waktu_datang, waktu_kembali)
    cetak_struk(data_sewa[id_sewa])
    admin(f"Mohon motor dikembalikan paling lambat {teks_waktu(waktu_kembali)}, ya Kak.")
    print(f"        {teks_denda()}.")
    print(f"\n[Admin] Terima kasih sudah datang di toko kami, {NAMA_TOKO}!")
    print("        Selamat berkendara dan hati-hati di jalan.")

def tampilkan_ketentuan(motor, satuan, jumlah, jenis_hari, hari_mulai, member):
    harga = hitung_harga_sewa(motor, satuan, jenis_hari)
    total, diskon, total_biaya = hitung_biaya(harga, jumlah, member)
    print(f"\n  === KETENTUAN HARGA: {motor['merek']} {motor['tipe']}"
          f" ({motor['kategori']}) - {motor['plat']} ===")
    if jenis_hari == "Weekend":
        baris("Hari sewa", f"Weekend (+{rupiah(TAMBAHAN_WEEKEND)} / {satuan.lower()})")
    elif jenis_hari == "Weekday":
        baris("Hari sewa", teks_jenis_hari(jenis_hari, hari_mulai, jumlah, satuan))
    baris("Harga sewa", f"{rupiah(harga)} / {satuan.lower()}")
    baris("Lama sewa", f"{jumlah} {satuan}")
    if member:
        baris(f"Diskon member {DISKON_MEMBER}%", "-" + rupiah(diskon))
    print("  " + "-" * 42)
    baris("TOTAL BIAYA", rupiah(total_biaya))
    print("\n  Ketentuan:")
    print(f"   1. {teks_denda()}")
    print("      (dihitung dari harga sewa sesuai satuan sewa).")
    print("   2. Wajib menyerahkan jaminan KTP atau KTM asli;")
    print("      dikembalikan saat motor kembali.")

def simpan_transaksi(pelanggan, motor, jaminan, satuan, jumlah, jenis_hari,
                     hari_mulai, member, waktu_datang, waktu_kembali):
    global nomor_sewa
    harga = hitung_harga_sewa(motor, satuan, jenis_hari)
    total, diskon, total_biaya = hitung_biaya(harga, jumlah, member)
    nomor_sewa += 1
    data_sewa[nomor_sewa] = {
        "id": nomor_sewa, "kode": f"MRG-{nomor_sewa:04d}",
        "nik": pelanggan["nik"], "nama": pelanggan["nama"], "hp": pelanggan["hp"],
        "tgl_lahir": pelanggan["tgl_lahir"], "id_motor": motor["id"],
        "jaminan": jaminan, "satuan": satuan, "jumlah": jumlah, "hari": jenis_hari,
        "hari_mulai": hari_mulai, "tarif_satuan": harga, "total": total, "diskon": diskon, "member": member,
        "tgl_datang": waktu_datang.strftime(FORMAT_WAKTU),
        "tgl_kembali": waktu_kembali.strftime(FORMAT_WAKTU),
        "denda": 0, "status": "Berjalan",
    }
    motor["status"] = "Disewa"
    simpan_database()
    return nomor_sewa

def cetak_struk(t):
    m = data_motor.get(t["id_motor"])
    nama_motor = "-"
    if m is not None:
        nama_motor = f"{m['merek']} {m['tipe']} ({m['plat']})"
    durasi = f"{t['jumlah']} {t['satuan']}"
    ket_hari = teks_jenis_hari(t["hari"], t.get("hari_mulai", "-"), t["jumlah"], t["satuan"])
    if ket_hari:
        durasi += f" - {ket_hari}"
    print("\n  " + "=" * 18 + f" STRUK {NAMA_TOKO.upper()} " + "=" * 18)
    baris("Kode transaksi", t["kode"])
    baris("Nama penyewa", t["nama"])
    baris("No. NIK", t["nik"])
    baris("No. Telepon", t["hp"])
    baris("Tanggal lahir", t["tgl_lahir"])
    baris("Merek / Tipe", nama_motor)
    baris("Durasi sewa", durasi)
    baris("Tanggal datang", teks_waktu(baca_waktu(t.get("tgl_datang"))))
    baris("Batas kembali", teks_waktu(baca_waktu(t.get("tgl_kembali"))))
    baris("Harga sewa", f"{rupiah(t['tarif_satuan'])} / {t['satuan'].lower()}")
    if t["diskon"] > 0:
        baris(f"Diskon member {DISKON_MEMBER}%", "-" + rupiah(t["diskon"]))
    baris("TOTAL BIAYA", rupiah(t["total"] - t["diskon"]))
    print("  " + "-" * 56)
    print("  Peringatan:")
    print(f"  {teks_denda()}.")
    print("  " + "=" * 56)
# =====================================================================
# CRUD DATA MOTOR
# =====================================================================
def cari_motor_by_id(pesan):
    id_motor = input_angka(pesan)
    if id_motor in data_motor:
        return data_motor[id_motor]
    print("  ! Motor dengan ID tersebut tidak ditemukan.")
    return None

def tambah_motor():
    print("\n-- Tambah Motor --")
    kategori = input_pilihan("  Kategori (Matic/Kopling/Manual): ", KATEGORI)
    merek = input_pilihan("  Merek (Yamaha/Honda/Suzuki): ", MEREK)
    tipe = input_teks("  Tipe (mis. Vario 125): ")
    jumlah_unit = input_angka("  Jumlah unit (1-5): ", 1, 5)
    jam = input_angka("  Tarif per jam (Rp): ", 1000, 10000000)
    hari = input_angka("  Tarif per hari (Rp): ", 1000, 10000000)
    minggu = input_angka("  Tarif per minggu (Rp): ", 1000, 10000000)
    plat_baru = []
    for unit in range(1, jumlah_unit + 1):
        while True:
            plat = input_teks(f"  Plat nomor unit {unit}: ").upper()
            if plat_sudah_ada(plat) or plat in plat_baru:
                print("  ! Plat sudah terdaftar.")
            else:
                break
        plat_baru.append(plat)
    for plat in plat_baru:
        id_baru = simpan_motor(kategori, merek, tipe, plat, jam, hari, minggu)
        print(f"Motor {merek} {tipe} ({plat}) berhasil ditambahkan, ID {id_baru}.")
    simpan_database()

def ubah_motor():
    if not tampil_motor(list(data_motor.values())):
        return
    m = cari_motor_by_id("\nID motor yang diubah: ")
    if m is None:
        return
    print("(Tekan Enter untuk mempertahankan nilai lama)")
    kategori = input_pilihan(f"  Kategori [{m['kategori']}]: ", KATEGORI, m["kategori"])
    merek = input_pilihan(f"  Merek [{m['merek']}]: ", MEREK, m["merek"])
    tipe = input_teks(f"  Tipe [{m['tipe']}]: ", m["tipe"])
    while True:
        plat = input_teks(f"  Plat [{m['plat']}]: ", m["plat"]).upper()
        if plat_sudah_ada(plat, m["id"]):
            print("  ! Plat sudah dipakai motor lain.")
        else:
            break
    jam = input_angka(f"  Tarif/jam [{m['tarif_jam']}]: ", 1000, 10000000, m["tarif_jam"])
    hari = input_angka(f"  Tarif/hari [{m['tarif_hari']}]: ", 1000, 10000000, m["tarif_hari"])
    minggu = input_angka(f"  Tarif/minggu [{m['tarif_minggu']}]: ", 1000, 10000000, m["tarif_minggu"])
    m.update({"kategori": kategori, "merek": merek, "tipe": tipe, "plat": plat,
              "tarif_jam": jam, "tarif_hari": hari, "tarif_minggu": minggu})
    simpan_database()
    print("Data motor berhasil diperbarui.")

def hapus_motor():
    if not tampil_motor(list(data_motor.values())):
        return
    m = cari_motor_by_id("\nID motor yang dihapus: ")
    if m is None:
        return
    punya_riwayat = False
    for t in data_sewa.values():
        if t["id_motor"] == m["id"]:
            punya_riwayat = True
            break
    if m["status"] == "Disewa":
        print("Motor sedang disewa, tidak dapat dihapus.")
    elif punya_riwayat:
        print("Motor punya riwayat penyewaan, tidak dapat dihapus.")
    elif konfirmasi(f"Hapus {m['merek']} {m['tipe']} ({m['plat']})?"):
        del data_motor[m["id"]]
        simpan_database()
        print("Motor berhasil dihapus.")

def cari_motor():
    kata = input_teks("  Kata kunci (kategori/merek/tipe/plat): ").lower()
    hasil = []
    for m in data_motor.values():
        gabungan = (m["kategori"] + " " + m["merek"] + " "
                    + m["tipe"] + " " + m["plat"]).lower()
        if kata in gabungan:
            hasil.append(m)
    tampil_motor(hasil)

def menu_motor():
    while True:
        print("\n=== KELOLA DATA MOTOR ===")
        print(" 1. Lihat semua motor")
        print(" 2. Cari motor")
        print(" 3. Tambah motor")
        print(" 4. Ubah data motor")
        print(" 5. Hapus motor")
        print(" 0. Kembali")
        pilihan = input("Pilih menu: ").strip()
        if pilihan == "1":
            tampil_motor(list(data_motor.values()))
        elif pilihan == "2":
            cari_motor()
        elif pilihan == "3":
            tambah_motor()
        elif pilihan == "4":
            ubah_motor()
        elif pilihan == "5":
            hapus_motor()
        elif pilihan == "0":
            break
        else:
            print("Pilihan tidak valid.")
# =====================================================================
# CRUD TRANSAKSI PENYEWAAN
# =====================================================================
def tampil_transaksi(daftar):
    if len(daftar) == 0:
        print("Data transaksi tidak ditemukan.")
        return False
    print("-" * 111)
    print(f"{'ID':<4}{'Kode':<10}{'Penyewa':<16}{'Motor':<28}{'Durasi':<17}"
          f"{'Total Bayar':<13}{'Kembali':<13}Status")
    print("-" * 111)
    for t in daftar:
        m = data_motor.get(t["id_motor"])
        nama_motor = (m["tipe"] + " (" + m["plat"] + ")") if m is not None else "-"
        durasi = f"{t['jumlah']} {t['satuan']}"
        if t["hari"] != "-":
            durasi += " " + t["hari"]
        kembali = baca_waktu(t.get("tgl_kembali"))
        teks_kembali = kembali.strftime("%d-%m %H:%M") if kembali is not None else "-"
        print(f"{t['id']:<4}{t['kode']:<10}{t['nama']:<16}{nama_motor:<28}"
              f"{durasi:<17}{rupiah(total_bayar(t)):<13}{teks_kembali:<13}{t['status']}")
    print("-" * 111)
    return True

def transaksi_berjalan():
    hasil = []
    for t in data_sewa.values():
        if t["status"] == "Berjalan":
            hasil.append(t)
    return hasil

def cari_transaksi_by_id(pesan):
    id_sewa = input_angka(pesan)
    if id_sewa in data_sewa:
        return data_sewa[id_sewa]
    print("  ! Transaksi dengan ID tersebut tidak ditemukan.")
    return None

def ubah_transaksi():
    if not tampil_transaksi(transaksi_berjalan()):
        return
    t = cari_transaksi_by_id("\nID transaksi yang diubah: ")
    if t is None:
        return
    if t["status"] == "Selesai":
        print("Transaksi yang sudah selesai tidak dapat diubah.")
        return
    print("(Tekan Enter untuk mempertahankan nilai lama)")
    print("(Data diri diubah lewat menu Kelola Data Pelanggan)")
    jaminan = input_pilihan(f"  Jaminan KTP/KTM [{t['jaminan']}]: ", JAMINAN, t["jaminan"])
    batas = BATAS[t["satuan"]]
    mulai = t.get("hari_mulai", "-")
    if t["hari"] == "Weekday" and t["satuan"] == "Hari" and mulai in HARI_WEEKDAY:
        batas = len(HARI_WEEKDAY) - HARI_WEEKDAY.index(mulai)   # tidak boleh lewat Jumat
    jumlah = input_angka(f"  Lama sewa ({t['satuan'].lower()}, maks. {batas}) [{t['jumlah']}]: ",
                         1, batas, t["jumlah"])
    t["jaminan"] = jaminan
    t["jumlah"] = jumlah
    datang = baca_waktu(t.get("tgl_datang"))
    if datang is not None:                       # batas kembali ikut menyesuaikan lama sewa
        t["tgl_kembali"] = hitung_waktu_kembali(datang, t["satuan"], jumlah).strftime(FORMAT_WAKTU)
    t["total"] = jumlah * t["tarif_satuan"]
    t["diskon"] = t["total"] * DISKON_MEMBER // 100 if t["member"] else 0
    simpan_database()
    print("Data transaksi berhasil diperbarui.")
    if datang is not None:
        print(f"  Kembali paling lambat: {teks_waktu(baca_waktu(t['tgl_kembali']))}")

def pengembalian():
    if not tampil_transaksi(transaksi_berjalan()):
        return
    t = cari_transaksi_by_id("\nID transaksi yang dikembalikan: ")
    if t is None:
        return
    if t["status"] == "Selesai":
        print("Transaksi ini sudah diselesaikan.")
        return
    satuan = t["satuan"]
    print(f"\n  Tanggal datang       : {teks_waktu(baca_waktu(t.get('tgl_datang')))}")
    print(f"  Kembali paling lambat: {teks_waktu(baca_waktu(t.get('tgl_kembali')))}")
    print(f"  Waktu sekarang       : {teks_waktu(waktu_sekarang())}")
    saran = hitung_telat(t)
    if saran is None:                            # transaksi lama tanpa tanggal
        telat = input_angka(f"  Terlambat berapa {satuan.lower()}? (0 = tepat waktu): ", 0, 1000)
    else:
        telat = input_angka(f"  Terlambat berapa {satuan.lower()}? "
                            f"(Enter = {saran} sesuai waktu sekarang): ", 0, 1000, saran)
    # denda = lama terlambat x harga sewa x persen denda sesuai satuan sewa
    t["denda"] = telat * t["tarif_satuan"] * DENDA[satuan] // 100
    t["status"] = "Selesai"
    if t["id_motor"] in data_motor:
        data_motor[t["id_motor"]]["status"] = "Tersedia"
    simpan_database()
    print("\n  Motor dikembalikan " + ("tepat waktu." if telat == 0
          else f"dengan keterlambatan {telat} {satuan.lower()} (denda {DENDA[satuan]}%)."))
    baris("Total sewa", rupiah(t["total"]), 14)
    if t["diskon"] > 0:
        baris("Diskon member", "-" + rupiah(t["diskon"]), 14)
    baris("Denda", rupiah(t["denda"]), 14)
    baris("TOTAL BAYAR", rupiah(total_bayar(t)), 14)
    print(f"\n[Admin] {t['jaminan']} Kakak kami kembalikan. "
          f"Terima kasih sudah menyewa di {NAMA_TOKO}!")

def hapus_transaksi():
    if not tampil_transaksi(list(data_sewa.values())):
        return
    t = cari_transaksi_by_id("\nID transaksi yang dihapus: ")
    if t is None:
        return
    if konfirmasi(f"Hapus transaksi {t['kode']} atas nama {t['nama']}?"):
        if t["status"] == "Berjalan" and t["id_motor"] in data_motor:
            data_motor[t["id_motor"]]["status"] = "Tersedia"
        del data_sewa[t["id"]]
        simpan_database()
        print("Transaksi berhasil dihapus.")

def menu_transaksi():
    while True:
        print("\n=== KELOLA TRANSAKSI PENYEWAAN ===")
        print(" 1. Lihat semua transaksi")
        print(" 2. Lihat yang sedang berjalan")
        print(" 3. Ubah data transaksi")
        print(" 4. Pengembalian motor")
        print(" 5. Hapus transaksi")
        print(" 0. Kembali")
        pilihan = input("Pilih menu: ").strip()
        if pilihan == "1":
            tampil_transaksi(list(data_sewa.values()))
        elif pilihan == "2":
            tampil_transaksi(transaksi_berjalan())
        elif pilihan == "3":
            ubah_transaksi()
        elif pilihan == "4":
            pengembalian()
        elif pilihan == "5":
            hapus_transaksi()
        elif pilihan == "0":
            break
        else:
            print("Pilihan tidak valid.")
# =====================================================================
# LAPORAN
# =====================================================================
def jumlahkan(daftar, indeks=0):
    if indeks == len(daftar):
        return 0
    return daftar[indeks] + jumlahkan(daftar, indeks + 1)

def laporan():
    total_motor = len(data_motor)
    tersedia = 0
    for m in data_motor.values():
        if m["status"] == "Tersedia":
            tersedia += 1
    disewa = total_motor - tersedia

    pendapatan_per_transaksi = []
    berjalan = 0
    denda_total = 0
    diskon_total = 0
    for t in data_sewa.values():
        if t["status"] == "Selesai":
            pendapatan_per_transaksi.append(total_bayar(t))
            denda_total += t["denda"]
            diskon_total += t["diskon"]
        else:
            berjalan += 1

    print("\n=== LAPORAN RINGKAS ===")
    print(f"  Pelanggan terdaftar: {len(data_pelanggan)}")
    print(f"  Total motor        : {total_motor} (tersedia {tersedia}, disewa {disewa})")
    print(f"  Sewa berjalan      : {berjalan}")
    print(f"  Transaksi selesai  : {len(pendapatan_per_transaksi)}")
    pendapatan = jumlahkan(pendapatan_per_transaksi)
    print(f"  Total pendapatan   : {rupiah(pendapatan)} "
          f"(denda {rupiah(denda_total)}, diskon member {rupiah(diskon_total)})")

    if len(pendapatan_per_transaksi) > 0:
        rata_rata = pendapatan // len(pendapatan_per_transaksi)
        print(f"  Rata-rata/transaksi: {rupiah(rata_rata)}")
        print(f"  Terbesar / terkecil: {rupiah(max(pendapatan_per_transaksi))}"
              f" / {rupiah(min(pendapatan_per_transaksi))}")
    else:
        print("  Rata-rata/transaksi: belum ada transaksi selesai")

    semua = list(data_sewa.values())
    terakhir = semua[-3:]
    if len(terakhir) > 0:
        print("\n  3 transaksi terakhir:")
        for t in terakhir:
            print(f"   {t['kode']} - {t['nama']} - {t['jumlah']} {t['satuan']} - {t['status']}")

    print("\n  Stok tersedia per kategori & merek:")
    for kat in KATEGORI:
        print(f"   {kat}")
        for mrk in MEREK:
            jumlah = 0
            for m in data_motor.values():
                if m["kategori"] == kat and m["merek"] == mrk and m["status"] == "Tersedia":
                    jumlah += 1
            print(f"     - {mrk:<7}: {jumlah} unit")

    merek_ada = set()
    di_semua_kategori = set(MEREK)
    for kat in KATEGORI:
        ada = merek_tersedia_set(kat)
        merek_ada = merek_ada | ada
        di_semua_kategori = di_semua_kategori & ada
    merek_habis = set(MEREK) - merek_ada
    print("\n  Analisis merek:")
    print("   Merek tersedia           :", ", ".join(sorted(merek_ada)) or "-")
    print("   Ada di semua kategori    :", ", ".join(sorted(di_semua_kategori)) or "-")
    print("   Merek yang stoknya habis :", ", ".join(sorted(merek_habis)) or "-")
# =====================================================================
# MENU UTAMA (SETELAH LOGIN) & PROGRAM UTAMA
# =====================================================================
# =====================================================================
# KELOLA ADMIN
# =====================================================================
def tambah_admin():
    print("\n-- Tambah Admin --")
    username = input_teks("  Username admin baru: ")
    if username in data_admin:
        print("  ! Username sudah dipakai.")
        return
    while True:
        password = input_sandi("  Password (bebas): ")
        if password == "":
            print("  ! Password tidak boleh kosong.")
            continue
        ulang = input_sandi("  Ulangi password: ")
        if password != ulang:
            print("  ! Konfirmasi password tidak sama.")
            continue
        break
    data_admin[username] = hash_password(password)
    simpan_database()
    print(f"Admin '{username}' berhasil ditambahkan.")

def tampil_admin(username):
    print("\n-- Daftar Admin --")
    nomor = 0
    for nama in data_admin:
        nomor += 1
        print(f"  {nomor}. {nama}" + ("  (Anda)" if nama == username else ""))

def hapus_admin(username):
    tampil_admin(username)
    target = input_teks("\n  Username admin yang dihapus: ")
    if target not in data_admin:
        print("  ! Admin tidak ditemukan.")
    elif target == username:
        print("  ! Tidak bisa menghapus akun yang sedang dipakai.")
    elif konfirmasi(f"Hapus admin '{target}'?"):
        del data_admin[target]
        simpan_database()
        print("Admin berhasil dihapus.")

def menu_admin(username):
    while True:
        print("\n=== KELOLA ADMIN ===")
        print(" 1. Lihat daftar admin")
        print(" 2. Tambah admin")
        print(" 3. Hapus admin")
        print(" 0. Kembali")
        pilihan = input("Pilih menu: ").strip()
        if pilihan == "1":
            tampil_admin(username)
        elif pilihan == "2":
            tambah_admin()
        elif pilihan == "3":
            hapus_admin(username)
        elif pilihan == "0":
            break
        else:
            print("Pilihan tidak valid.")

def menu_utama(username):
    while True:
        print(f"\n=== MENU UTAMA === (login sebagai: {username})")
        print(" 1. Layani Pelanggan (Penyewaan Baru)")
        print(" 2. Kelola Data Motor")
        print(" 3. Kelola Data Pelanggan")
        print(" 4. Kelola Transaksi Penyewaan")
        print(" 5. Laporan Ringkas")
        print(" 6. Ganti Password")
        print(" 7. Kelola Admin")
        print(" 0. Logout")
        pilihan = input("Pilih menu: ").strip()
        if pilihan == "1":
            layani_pelanggan()
        elif pilihan == "2":
            menu_motor()
        elif pilihan == "3":
            menu_pelanggan()
        elif pilihan == "4":
            menu_transaksi()
        elif pilihan == "5":
            laporan()
        elif pilihan == "6":
            ganti_password(username)
        elif pilihan == "7":
            menu_admin(username)
        elif pilihan == "0":
            print(f"\nAnda telah logout. Sampai jumpa, {username}!")
            break
        elif pilihan == "":
            pass
        else:
            print("Pilihan tidak valid.")

def main():
    banner()
    muat_database()
    while True:
        print("\n=== MOTORENTGO ===")
        print(" 1. Login")
        print(" 0. Keluar dari program")
        pilihan = input("Pilih menu: ").strip()
        if pilihan == "1":
            username = login()
            if username is not None:
                menu_utama(username)
        elif pilihan == "0":
            break
        else:
            print("Pilihan tidak valid.")
    print(f"\nTerima kasih sudah datang di toko kami, {NAMA_TOKO}! Sampai jumpa lagi.")

main()
