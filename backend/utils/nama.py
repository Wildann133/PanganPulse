"""Nama komoditas untuk DITAMPILKAN. Nilai asli di database dan URL tidak diubah."""


def nama_komoditas(nama):
    """'CABAI RAWIT' -> 'Cabai Rawit'. Nama panjang bergaris miring hanya dipakai di data 2025:
    'IKAN KEMBUNG/IKAN GEMBUNG/...' -> 'Ikan Kembung (data 2025)', agar beda dari 'Ikan Kembung' 2026."""
    pendek, miring, _ = str(nama).partition("/")
    return pendek.strip().title() + (" (data 2025)" if miring else "")


def nama_daerah(nama):
    """'Kota. Bogor' (bentuk dari ETL) -> 'Kota Bogor'. Hanya untuk ditampilkan."""
    return str(nama).replace("Kota. ", "Kota ", 1)
