"""
Load data RS Sehat Selalu ke OpenSearch.
Perbaikan:
  1. Hapus kategori item di luar deskripsi (Administrasi, Rawat Inap/ICU)
  2. Tambah field status_konfirmasi_asuransi & tipe_pembayaran di tagihan
  3. Pisahkan rs_tagihan menjadi index tersendiri (tidak embedded di rs_operasi)
"""

from opensearchpy import OpenSearch, helpers

client = OpenSearch(
    hosts=[{"host": "localhost", "port": 9200}],
    http_auth=("admin", "admin"),
    use_ssl=False,
    verify_certs=False,
)


def recreate(index: str, mapping: dict):
    if client.indices.exists(index=index):
        client.indices.delete(index=index)
    client.indices.create(index=index, body=mapping)
    print(f"  created  : {index}")


def bulk(index: str, docs: list[dict]):
    actions = [{"_index": index, "_source": d} for d in docs]
    ok, errs = helpers.bulk(client, actions)
    print(f"  indexed  : {ok} docs into {index}" + (f" | errors: {errs}" if errs else ""))


# ─────────────────────────────────────────────────────────────────────────────
# 1. DEPARTEMEN
# ─────────────────────────────────────────────────────────────────────────────
recreate("rs_departemen", {"mappings": {"properties": {
    "id_dept":      {"type": "integer"},
    "nama_dept":    {"type": "keyword"},
    "spesialisasi": {"type": "keyword"},
    "keterangan":   {"type": "text"},
}}})

bulk("rs_departemen", [
    {"id_dept": 1, "nama_dept": "Kardiologi", "spesialisasi": "Jantung",
     "keterangan": "Departemen spesialis jantung dan pembuluh darah. Menangani penyakit kardiovaskular seperti serangan jantung, aritmia, dan gagal jantung."},
    {"id_dept": 2, "nama_dept": "Neurologi",  "spesialisasi": "Saraf",
     "keterangan": "Departemen spesialis saraf. Menangani gangguan sistem saraf pusat dan tepi, seperti stroke, epilepsi, dan tumor otak."},
])

# ─────────────────────────────────────────────────────────────────────────────
# 2. DOKTER
# ─────────────────────────────────────────────────────────────────────────────
recreate("rs_dokter", {"mappings": {"properties": {
    "id_dokter":    {"type": "integer"},
    "nama_dokter":  {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
    "id_dept":      {"type": "integer"},
    "departemen":   {"type": "keyword"},
    "spesialisasi": {"type": "keyword"},
    "tim_medis":    {"type": "keyword"},
}}})

bulk("rs_dokter", [
    {"id_dokter": 101, "nama_dokter": "Dr. Budi",    "id_dept": 1, "departemen": "Kardiologi", "spesialisasi": "Jantung", "tim_medis": ["Tim Gercep"]},
    {"id_dokter": 102, "nama_dokter": "Dr. Badu",    "id_dept": 1, "departemen": "Kardiologi", "spesialisasi": "Jantung", "tim_medis": ["Tim Gercep"]},
    {"id_dokter": 103, "nama_dokter": "Dr. Bagas",   "id_dept": 1, "departemen": "Kardiologi", "spesialisasi": "Jantung", "tim_medis": ["Tim Jantung Sehat"]},
    {"id_dokter": 104, "nama_dokter": "Dr. Benny",   "id_dept": 1, "departemen": "Kardiologi", "spesialisasi": "Jantung", "tim_medis": ["Tim Jantung Sehat"]},
    {"id_dokter": 201, "nama_dokter": "Dr. Beduh",   "id_dept": 2, "departemen": "Neurologi",  "spesialisasi": "Saraf",   "tim_medis": ["Tim Gercep"]},
    {"id_dokter": 202, "nama_dokter": "Dr. Berta",   "id_dept": 2, "departemen": "Neurologi",  "spesialisasi": "Saraf",   "tim_medis": ["Tim Saraf Prima"]},
    {"id_dokter": 203, "nama_dokter": "Dr. Bastian", "id_dept": 2, "departemen": "Neurologi",  "spesialisasi": "Saraf",   "tim_medis": ["Tim Saraf Prima"]},
])

# ─────────────────────────────────────────────────────────────────────────────
# 3. TIM MEDIS  (+ junction anggota_tim nested)
# ─────────────────────────────────────────────────────────────────────────────
recreate("rs_tim_medis", {"mappings": {"properties": {
    "id_tim":     {"type": "integer"},
    "nama_tim":   {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
    "keterangan": {"type": "text"},
    "anggota_tim": {"type": "nested", "properties": {
        "id_dokter":   {"type": "integer"},
        "nama_dokter": {"type": "text"},
        "id_dept":     {"type": "integer"},
        "departemen":  {"type": "keyword"},
    }},
}}})

bulk("rs_tim_medis", [
    {
        "id_tim": 601, "nama_tim": "Tim Gercep",
        "keterangan": "Tim operasi darurat khusus pasien VIP. Terdiri dari 2 dokter Kardiologi dan 1 dokter Neurologi.",
        "anggota_tim": [
            {"id_dokter": 101, "nama_dokter": "Dr. Budi",  "id_dept": 1, "departemen": "Kardiologi"},
            {"id_dokter": 102, "nama_dokter": "Dr. Badu",  "id_dept": 1, "departemen": "Kardiologi"},
            {"id_dokter": 201, "nama_dokter": "Dr. Beduh", "id_dept": 2, "departemen": "Neurologi"},
        ],
    },
    {
        "id_tim": 602, "nama_tim": "Tim Jantung Sehat",
        "keterangan": "Tim spesialis jantung reguler.",
        "anggota_tim": [
            {"id_dokter": 103, "nama_dokter": "Dr. Bagas", "id_dept": 1, "departemen": "Kardiologi"},
            {"id_dokter": 104, "nama_dokter": "Dr. Benny", "id_dept": 1, "departemen": "Kardiologi"},
        ],
    },
    {
        "id_tim": 603, "nama_tim": "Tim Saraf Prima",
        "keterangan": "Tim spesialis saraf reguler.",
        "anggota_tim": [
            {"id_dokter": 202, "nama_dokter": "Dr. Berta",   "id_dept": 2, "departemen": "Neurologi"},
            {"id_dokter": 203, "nama_dokter": "Dr. Bastian", "id_dept": 2, "departemen": "Neurologi"},
        ],
    },
])

# ─────────────────────────────────────────────────────────────────────────────
# 4. PASIEN
# ─────────────────────────────────────────────────────────────────────────────
recreate("rs_pasien", {"mappings": {"properties": {
    "id_pasien":   {"type": "integer"},
    "nama_pasien": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
    "kategori":    {"type": "keyword"},
    "penanggung_jawab": {"properties": {
        "id_pj":    {"type": "integer"},
        "nama_pj":  {"type": "text"},
        "hubungan": {"type": "keyword"},
        "no_telp":  {"type": "keyword"},
    }},
    "asuransi": {"properties": {
        "id_asuransi":   {"type": "integer"},
        "nama_asuransi": {"type": "keyword"},
        "no_polis":      {"type": "keyword"},
        "limit_cover":   {"type": "long"},
    }},
    "tipe_pembayaran": {"type": "keyword"},   # "Asuransi" | "Pribadi"
}}})

bulk("rs_pasien", [
    {
        "id_pasien": 301, "nama_pasien": "Bapak Santoso Wibowo", "kategori": "VIP",
        "tipe_pembayaran": "Asuransi",
        "penanggung_jawab": {"id_pj": 401, "nama_pj": "Dewi Wibowo",    "hubungan": "Istri",  "no_telp": "0812-1111-0001"},
        "asuransi": {"id_asuransi": 501, "nama_asuransi": "Prudential Life", "no_polis": "PRU-2024-001", "limit_cover": 100_000_000},
    },
    {
        "id_pasien": 302, "nama_pasien": "Ibu Ratna Dewi", "kategori": "VIP",
        "tipe_pembayaran": "Pribadi",
        "penanggung_jawab": {"id_pj": 402, "nama_pj": "Bambang Dewi",  "hubungan": "Suami", "no_telp": "0812-1111-0002"},
    },
    {
        "id_pasien": 303, "nama_pasien": "Bapak Hendra Kusuma", "kategori": "VIP",
        "tipe_pembayaran": "Asuransi",
        "penanggung_jawab": {"id_pj": 403, "nama_pj": "Linda Kusuma",  "hubungan": "Istri",  "no_telp": "0812-1111-0003"},
        "asuransi": {"id_asuransi": 502, "nama_asuransi": "AXA Mandiri",     "no_polis": "AXA-2024-002", "limit_cover": 80_000_000},
    },
    {
        "id_pasien": 304, "nama_pasien": "Ibu Sari Pertiwi", "kategori": "VIP",
        "tipe_pembayaran": "Pribadi",
        "penanggung_jawab": {"id_pj": 404, "nama_pj": "Agus Pertiwi",  "hubungan": "Suami", "no_telp": "0812-1111-0004"},
    },
    {
        "id_pasien": 305, "nama_pasien": "Bapak Firmansyah", "kategori": "VIP",
        "tipe_pembayaran": "Asuransi",
        "penanggung_jawab": {"id_pj": 405, "nama_pj": "Rina Firmansyah","hubungan": "Istri",  "no_telp": "0812-1111-0005"},
        "asuransi": {"id_asuransi": 503, "nama_asuransi": "Allianz Life",    "no_polis": "ALZ-2024-003", "limit_cover": 120_000_000},
    },
])

# ─────────────────────────────────────────────────────────────────────────────
# 5. OPERASI  (tanpa tagihan embedded — hanya simpan id_tagihan sebagai FK)
# ─────────────────────────────────────────────────────────────────────────────
recreate("rs_operasi", {"mappings": {"properties": {
    "id_operasi":    {"type": "integer"},
    "waktu_operasi": {"type": "date"},
    "diagnosa":      {"type": "text"},
    "ruangan":       {"type": "keyword"},
    "id_pasien":     {"type": "integer"},
    "nama_pasien":   {"type": "keyword"},
    "id_tim":        {"type": "integer"},
    "nama_tim":      {"type": "keyword"},
    "id_tagihan":    {"type": "integer"},   # FK → rs_tagihan
}}})

bulk("rs_operasi", [
    {"id_operasi": 701, "waktu_operasi": "2026-03-10", "diagnosa": "Serangan Jantung Akut",   "ruangan": "OK-1", "id_pasien": 301, "nama_pasien": "Bapak Santoso Wibowo", "id_tim": 601, "nama_tim": "Tim Gercep", "id_tagihan": 801},
    {"id_operasi": 702, "waktu_operasi": "2026-03-14", "diagnosa": "Stroke Iskemik",           "ruangan": "OK-2", "id_pasien": 302, "nama_pasien": "Ibu Ratna Dewi",       "id_tim": 601, "nama_tim": "Tim Gercep", "id_tagihan": 802},
    {"id_operasi": 703, "waktu_operasi": "2026-03-17", "diagnosa": "Tumor Otak Stadium Awal",  "ruangan": "OK-3", "id_pasien": 303, "nama_pasien": "Bapak Hendra Kusuma",  "id_tim": 601, "nama_tim": "Tim Gercep", "id_tagihan": 803},
    {"id_operasi": 704, "waktu_operasi": "2026-03-20", "diagnosa": "Aritmia Ventrikel",        "ruangan": "OK-1", "id_pasien": 304, "nama_pasien": "Ibu Sari Pertiwi",     "id_tim": 601, "nama_tim": "Tim Gercep", "id_tagihan": 804},
    {"id_operasi": 705, "waktu_operasi": "2026-03-23", "diagnosa": "Epilepsi Refrakter",       "ruangan": "OK-2", "id_pasien": 305, "nama_pasien": "Bapak Firmansyah",     "id_tim": 601, "nama_tim": "Tim Gercep", "id_tagihan": 805},
])

# ─────────────────────────────────────────────────────────────────────────────
# 6. TAGIHAN  (index tersendiri — FIX utama)
#    • Hapus kategori "Administrasi" dan "Rawat Inap" (tidak ada di deskripsi)
#    • Hanya 5 kategori sah: Jasa Dokter, Tindakan Medis, Obat, Penunjang, Obat Pulang
#    • Tambah tipe_pembayaran (Asuransi / Pribadi)
#    • Tambah status_konfirmasi_asuransi
#    • Total biaya disesuaikan setelah penghapusan item ilegal
# ─────────────────────────────────────────────────────────────────────────────
recreate("rs_tagihan", {"mappings": {"properties": {
    "id_tagihan":                 {"type": "integer"},
    "id_operasi":                 {"type": "integer"},   # FK → rs_operasi
    "id_pasien":                  {"type": "integer"},   # FK → rs_pasien
    "nama_pasien":                {"type": "keyword"},
    "diagnosa":                   {"type": "text"},      # denormalisasi dari operasi
    "total_biaya":                {"type": "long"},
    "total_cover_asuransi":       {"type": "long"},
    "sisa_bayar_mandiri":         {"type": "long"},
    "tipe_pembayaran":            {"type": "keyword"},   # "Asuransi" | "Pribadi"
    "metode_pembayaran":          {"type": "keyword"},   # "Tunai" | "Kartu Kredit" | "Asuransi + Tunai" | dst
    "status_bayar":               {"type": "keyword"},   # "Lunas" | "Belum Lunas"
    "tanggal_tagihan":            {"type": "date"},
    "status_konfirmasi_asuransi": {"type": "keyword"},   # "Dikonfirmasi" | "Menunggu" | null
    "item_layanan": {"type": "nested", "properties": {
        "id_item":           {"type": "integer"},
        "nama_item":         {"type": "text"},
        "kategori":          {"type": "keyword"},        # Jasa Dokter | Tindakan Medis | Obat | Penunjang | Obat Pulang
        "biaya":             {"type": "long"},
        "di_cover_asuransi": {"type": "boolean"},
    }},
    "bukti_bayar": {"properties": {
        "id_bukti":       {"type": "integer"},
        "no_bukti":       {"type": "keyword"},
        "tanggal_bayar":  {"type": "date"},
        "jumlah_dibayar": {"type": "long"},
        "keterangan":     {"type": "text"},
    }},
}}})

# Catatan perhitungan total setelah item di luar deskripsi dihapus:
# Op701: 15M+35M+4.5M+3M+2M        = 59.5M  | cover=57.5M  | sisa=2.0M
# Op702: 18M+38M+5.2M+3.5M+2M      = 66.7M  | cover=0      | sisa=66.7M
# Op703: 20M+40M+4.5M+2.5M+1.5M    = 68.5M  | cover=64.5M  | sisa=4.0M
# Op704: 15M+25M+4M+2.95M+3.5M     = 50.45M | cover=0      | sisa=50.45M
# Op705: 22M+50M+6M+5.5M+2M        = 85.5M  | cover=83.5M  | sisa=2.0M

bulk("rs_tagihan", [
    # ── Tagihan 801 – Santoso (Asuransi Prudential) ───────────────────────────
    {
        "id_tagihan": 801, "id_operasi": 701, "id_pasien": 301,
        "nama_pasien": "Bapak Santoso Wibowo", "diagnosa": "Serangan Jantung Akut",
        "total_biaya": 59_500_000, "total_cover_asuransi": 57_500_000, "sisa_bayar_mandiri": 2_000_000,
        "tipe_pembayaran": "Asuransi", "metode_pembayaran": "Asuransi + Tunai",
        "status_bayar": "Lunas", "tanggal_tagihan": "2026-03-13",
        "status_konfirmasi_asuransi": "Dikonfirmasi",
        "item_layanan": [
            {"id_item": 1001, "nama_item": "Jasa Dokter Bedah",    "kategori": "Jasa Dokter",    "biaya": 15_000_000, "di_cover_asuransi": True},
            {"id_item": 1002, "nama_item": "Tindakan Angioplasti", "kategori": "Tindakan Medis", "biaya": 35_000_000, "di_cover_asuransi": True},
            {"id_item": 1003, "nama_item": "Obat Antikoagulan",    "kategori": "Obat",           "biaya":  4_500_000, "di_cover_asuransi": True},
            {"id_item": 1004, "nama_item": "EKG & Ekokardiografi", "kategori": "Penunjang",      "biaya":  3_000_000, "di_cover_asuransi": True},
            {"id_item": 1005, "nama_item": "Obat Pulang (Statin)", "kategori": "Obat Pulang",    "biaya":  2_000_000, "di_cover_asuransi": False},
        ],
        "bukti_bayar": {"id_bukti": 901, "no_bukti": "BB-2026-0001", "tanggal_bayar": "2026-03-13", "jumlah_dibayar": 59_500_000, "keterangan": "Lunas – Prudential Life + tunai"},
    },
    # ── Tagihan 802 – Ratna (Pribadi – Kartu Kredit) ──────────────────────────
    {
        "id_tagihan": 802, "id_operasi": 702, "id_pasien": 302,
        "nama_pasien": "Ibu Ratna Dewi", "diagnosa": "Stroke Iskemik",
        "total_biaya": 66_700_000, "total_cover_asuransi": 0, "sisa_bayar_mandiri": 66_700_000,
        "tipe_pembayaran": "Pribadi", "metode_pembayaran": "Kartu Kredit",
        "status_bayar": "Lunas", "tanggal_tagihan": "2026-03-15",
        "status_konfirmasi_asuransi": None,
        "item_layanan": [
            {"id_item": 2001, "nama_item": "Jasa Dokter Spesialis Saraf", "kategori": "Jasa Dokter",    "biaya": 18_000_000, "di_cover_asuransi": False},
            {"id_item": 2002, "nama_item": "Tindakan Trombektomi",        "kategori": "Tindakan Medis", "biaya": 38_000_000, "di_cover_asuransi": False},
            {"id_item": 2003, "nama_item": "Obat Trombolitik",            "kategori": "Obat",           "biaya":  5_200_000, "di_cover_asuransi": False},
            {"id_item": 2004, "nama_item": "MRI Kepala",                  "kategori": "Penunjang",      "biaya":  3_500_000, "di_cover_asuransi": False},
            {"id_item": 2005, "nama_item": "Obat Pulang (Antiplatelet)",  "kategori": "Obat Pulang",    "biaya":  2_000_000, "di_cover_asuransi": False},
        ],
        "bukti_bayar": {"id_bukti": 902, "no_bukti": "BB-2026-0002", "tanggal_bayar": "2026-03-15", "jumlah_dibayar": 66_700_000, "keterangan": "Lunas – kartu kredit pribadi"},
    },
    # ── Tagihan 803 – Hendra (Asuransi AXA) ──────────────────────────────────
    {
        "id_tagihan": 803, "id_operasi": 703, "id_pasien": 303,
        "nama_pasien": "Bapak Hendra Kusuma", "diagnosa": "Tumor Otak Stadium Awal",
        "total_biaya": 68_500_000, "total_cover_asuransi": 64_500_000, "sisa_bayar_mandiri": 4_000_000,
        "tipe_pembayaran": "Asuransi", "metode_pembayaran": "Asuransi + Kartu Debit",
        "status_bayar": "Lunas", "tanggal_tagihan": "2026-03-19",
        "status_konfirmasi_asuransi": "Dikonfirmasi",
        "item_layanan": [
            {"id_item": 3001, "nama_item": "Jasa Dokter Bedah Saraf",   "kategori": "Jasa Dokter",    "biaya": 20_000_000, "di_cover_asuransi": True},
            {"id_item": 3002, "nama_item": "Tindakan Kraniotomi",       "kategori": "Tindakan Medis", "biaya": 40_000_000, "di_cover_asuransi": True},
            {"id_item": 3003, "nama_item": "Obat Kortikosteroid",       "kategori": "Obat",           "biaya":  4_500_000, "di_cover_asuransi": True},
            {"id_item": 3004, "nama_item": "CT-Scan Kepala",            "kategori": "Penunjang",      "biaya":  2_500_000, "di_cover_asuransi": False},
            {"id_item": 3005, "nama_item": "Obat Pulang (Anti-kejang)", "kategori": "Obat Pulang",    "biaya":  1_500_000, "di_cover_asuransi": False},
        ],
        "bukti_bayar": {"id_bukti": 903, "no_bukti": "BB-2026-0003", "tanggal_bayar": "2026-03-19", "jumlah_dibayar": 68_500_000, "keterangan": "Lunas – AXA Mandiri + kartu debit"},
    },
    # ── Tagihan 804 – Sari (Pribadi – Tunai, Belum Lunas) ─────────────────────
    {
        "id_tagihan": 804, "id_operasi": 704, "id_pasien": 304,
        "nama_pasien": "Ibu Sari Pertiwi", "diagnosa": "Aritmia Ventrikel",
        "total_biaya": 50_450_000, "total_cover_asuransi": 0, "sisa_bayar_mandiri": 50_450_000,
        "tipe_pembayaran": "Pribadi", "metode_pembayaran": "Tunai",
        "status_bayar": "Belum Lunas", "tanggal_tagihan": "2026-03-21",
        "status_konfirmasi_asuransi": None,
        "item_layanan": [
            {"id_item": 4001, "nama_item": "Jasa Dokter Kardiologi",     "kategori": "Jasa Dokter",    "biaya": 15_000_000, "di_cover_asuransi": False},
            {"id_item": 4002, "nama_item": "Pemasangan Defibrilator",    "kategori": "Tindakan Medis", "biaya": 25_000_000, "di_cover_asuransi": False},
            {"id_item": 4003, "nama_item": "Obat Anti-aritmia",          "kategori": "Obat",           "biaya":  4_000_000, "di_cover_asuransi": False},
            {"id_item": 4004, "nama_item": "EKG Holter 24 Jam",         "kategori": "Penunjang",       "biaya":  2_950_000, "di_cover_asuransi": False},
            {"id_item": 4005, "nama_item": "Obat Pulang (Beta Blocker)", "kategori": "Obat Pulang",    "biaya":  3_500_000, "di_cover_asuransi": False},
        ],
        # Tidak ada bukti_bayar karena belum lunas
    },
    # ── Tagihan 805 – Firmansyah (Asuransi Allianz) ───────────────────────────
    {
        "id_tagihan": 805, "id_operasi": 705, "id_pasien": 305,
        "nama_pasien": "Bapak Firmansyah", "diagnosa": "Epilepsi Refrakter",
        "total_biaya": 85_500_000, "total_cover_asuransi": 83_500_000, "sisa_bayar_mandiri": 2_000_000,
        "tipe_pembayaran": "Asuransi", "metode_pembayaran": "Asuransi + Kartu Kredit",
        "status_bayar": "Lunas", "tanggal_tagihan": "2026-03-25",
        "status_konfirmasi_asuransi": "Dikonfirmasi",
        "item_layanan": [
            {"id_item": 5001, "nama_item": "Jasa Dokter Bedah Saraf",    "kategori": "Jasa Dokter",    "biaya": 22_000_000, "di_cover_asuransi": True},
            {"id_item": 5002, "nama_item": "Tindakan Reseksi Kortikal",  "kategori": "Tindakan Medis", "biaya": 50_000_000, "di_cover_asuransi": True},
            {"id_item": 5003, "nama_item": "Obat Anti-epilepsi",         "kategori": "Obat",           "biaya":  6_000_000, "di_cover_asuransi": True},
            {"id_item": 5004, "nama_item": "EEG & MRI Fungsional",      "kategori": "Penunjang",       "biaya":  5_500_000, "di_cover_asuransi": True},
            {"id_item": 5005, "nama_item": "Obat Pulang (Anti-kejang)",  "kategori": "Obat Pulang",    "biaya":  2_000_000, "di_cover_asuransi": False},
        ],
        "bukti_bayar": {"id_bukti": 905, "no_bukti": "BB-2026-0005", "tanggal_bayar": "2026-03-25", "jumlah_dibayar": 85_500_000, "keterangan": "Lunas – Allianz Life + kartu kredit"},
    },
])

# ─────────────────────────────────────────────────────────────────────────────
# 7. KNOWLEDGE BASE
# ─────────────────────────────────────────────────────────────────────────────
recreate("rs_knowledge", {"mappings": {"properties": {
    "id":     {"type": "keyword"},
    "topik":  {"type": "keyword"},
    "judul":  {"type": "text"},
    "konten": {"type": "text", "analyzer": "standard"},
    "tags":   {"type": "keyword"},
}}})

bulk("rs_knowledge", [
    {"id": "kb-001", "topik": "Profil RS",   "judul": "Tentang RS Sehat Selalu",
     "konten": "Rumah Sakit Sehat Selalu memiliki dua departemen spesialis utama: Departemen Kardiologi (Jantung) dan Departemen Neurologi (Saraf). RS ini melayani pasien VIP dengan standar pelayanan tertinggi.",
     "tags": ["profil", "rumah sakit", "kardiologi", "neurologi"]},
    {"id": "kb-002", "topik": "Departemen",  "judul": "Departemen Kardiologi",
     "konten": "Departemen Kardiologi menangani penyakit jantung dan pembuluh darah seperti serangan jantung akut, aritmia ventrikel, dan gagal jantung. Dokter: Dr. Budi, Dr. Badu, Dr. Bagas, Dr. Benny.",
     "tags": ["kardiologi", "jantung", "dokter"]},
    {"id": "kb-003", "topik": "Departemen",  "judul": "Departemen Neurologi",
     "konten": "Departemen Neurologi menangani gangguan sistem saraf seperti stroke iskemik, tumor otak, dan epilepsi refrakter. Dokter: Dr. Beduh, Dr. Berta, Dr. Bastian.",
     "tags": ["neurologi", "saraf", "dokter"]},
    {"id": "kb-004", "topik": "Tim Medis",   "judul": "Tim Gercep – Tim Operasi Darurat VIP",
     "konten": "Tim Gercep adalah tim medis khusus untuk menangani operasi darurat pasien VIP. Anggota: Dr. Budi (Kardiologi), Dr. Badu (Kardiologi), Dr. Beduh (Neurologi). Total 3 dokter, 2 dari Kardiologi dan 1 dari Neurologi.",
     "tags": ["tim gercep", "operasi darurat", "VIP"]},
    {"id": "kb-005", "topik": "Pasien VIP",  "judul": "Pendaftaran Pasien VIP",
     "konten": "Penanggung jawab pasien VIP wajib menyerahkan informasi metode pembayaran (pribadi atau asuransi) kepada pihak pendaftaran sebelum proses medis dimulai.",
     "tags": ["VIP", "pendaftaran", "penanggung jawab", "pembayaran"]},
    {"id": "kb-006", "topik": "Pembayaran",  "judul": "Pembayaran Pribadi",
     "konten": "Pada pembayaran pribadi, sistem mencatat jenis layanan, biaya per item, dan total tagihan. Tagihan mencakup: jasa dokter, tindakan medis, obat-obatan, pemeriksaan penunjang, dan obat pulang. Metode: tunai atau kartu kredit.",
     "tags": ["pembayaran pribadi", "tunai", "kartu kredit", "tagihan"]},
    {"id": "kb-007", "topik": "Pembayaran",  "judul": "Pembayaran Asuransi",
     "konten": "Pada pembayaran asuransi, tagihan diklaim sesuai polis. Item yang tidak di-cover asuransi dibayar mandiri (tunai, kartu debit, atau kartu kredit). Admin RS mengkonfirmasi ke pihak asuransi item mana yang di-cover. Setelah lunas, pasien menerima bukti bayar.",
     "tags": ["asuransi", "polis", "cover", "konfirmasi", "bukti bayar"]},
    {"id": "kb-008", "topik": "Tagihan",     "judul": "Komponen Tagihan (5 Kategori Sah)",
     "konten": "Tagihan pasien hanya terdiri dari 5 kategori: (1) Jasa Dokter, (2) Tindakan Medis, (3) Obat, (4) Penunjang (lab/MRI/CT-Scan/EKG), (5) Obat Pulang.",
     "tags": ["tagihan", "komponen", "kategori", "jasa dokter", "tindakan medis", "obat", "penunjang"]},
    {"id": "kb-009", "topik": "Pembayaran",  "judul": "Bukti Pembayaran & Status Lunas",
     "konten": "Setelah seluruh tagihan dibayar, status diperbarui menjadi 'Lunas' dan pasien menerima bukti pembayaran yang memuat: nomor bukti, tanggal bayar, jumlah dibayar, dan keterangan metode.",
     "tags": ["bukti bayar", "lunas", "status pembayaran"]},
    {"id": "kb-010", "topik": "Operasi",     "judul": "Alur Operasi Darurat VIP",
     "konten": "Alur: 1) Penanggung jawab daftar & serahkan metode pembayaran. 2) Tim Gercep dipanggil. 3) Operasi di ruang OK. 4) Item layanan dicatat. 5) Tagihan diterbitkan; admin konfirmasi ke asuransi jika pakai asuransi. 6) Pasien lunasi tagihan & terima bukti bayar.",
     "tags": ["alur operasi", "darurat", "VIP", "Tim Gercep"]},
    {"id": "kb-011", "topik": "Pembayaran",  "judul": "Konfirmasi Asuransi",
     "konten": "Sebelum tagihan dikirim ke pasien, pihak administrasi RS melakukan konfirmasi ke perusahaan asuransi untuk memastikan item layanan mana yang di-cover. Status konfirmasi dicatat sebagai 'Dikonfirmasi' setelah proses selesai.",
     "tags": ["konfirmasi asuransi", "administrasi", "cover", "status konfirmasi"]},
])

print("\nSemua data berhasil di-load ke OpenSearch.")
print("  Indeks yang tersedia:")
for idx in ["rs_departemen", "rs_dokter", "rs_tim_medis", "rs_pasien", "rs_operasi", "rs_tagihan", "rs_knowledge"]:
    count = client.count(index=idx)["count"]
    print(f"    {idx:<20} → {count} dokumen")
