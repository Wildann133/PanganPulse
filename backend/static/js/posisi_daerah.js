/* Perbandingan Wilayah: sorot baris "Daerahku" dan ringkas posisinya. Angka dibaca dari tabel yang sudah dirender server. */
(function () {
    "use strict";

    var p = document.getElementById("pilihan").dataset;
    var box = document.getElementById("daerah-posisi");
    var rows = [].slice.call(document.querySelectorAll("#peringkat tbody tr"));
    if (!box) return;

    function perKab() { return p.level === "kabupaten_kota"; }
    function teks(tag, isi, cls) {
        var e = document.createElement(tag);
        e.textContent = isi;
        if (cls) e.className = cls;
        return e;
    }
    function tautan(label, url, params) {
        var a = teks("a", label, "kembali");
        a.href = url + "?" + new URLSearchParams(params).toString();
        return a;
    }

    // Harga besar, lalu selisih dan urutannya dalam bahasa sehari-hari.
    function kartuPosisi(r) {
        var selisih = Number(r.dataset.selisih), bulat = Math.round(Math.abs(selisih));
        var jenis = perKab() ? "kabupaten/kota" : "provinsi";
        var lebihMurah = rows.filter(function (x) { return Number(x.dataset.selisih) < selisih; }).length;
        var urutan;
        if (selisih >= 0) {
            urutan = r.dataset.peringkat === "1" ? "Paling mahal di antara " + rows.length + " " + jenis
                : "Termahal nomor " + r.dataset.peringkat + " dari " + rows.length + " " + jenis;
        } else {
            urutan = lebihMurah === 0 ? "Paling murah di antara " + rows.length + " " + jenis
                : "Termurah nomor " + (lebihMurah + 1) + " dari " + rows.length + " " + jenis;
        }
        box.appendChild(teks("p", p.nama + " di " + r.dataset.wilayah, "text-sm t-ink2"));
        box.appendChild(teks("p", r.dataset.harga, "t-h1 num"));
        box.appendChild(teks("p", bulat === 0 ? "Sama dengan harga rata-rata" :
            "Rp " + bulat.toLocaleString("id-ID") + (selisih > 0 ? " lebih mahal" : " lebih murah") + " dari rata-rata",
            "t-card-title " + (bulat === 0 ? "" : selisih > 0 ? "up" : "down")));
        box.appendChild(teks("p", urutan, "text-sm t-ink2"));
    }

    window.Daerahku.pantau(function (dk) {
        box.replaceChildren();
        rows.forEach(function (r) { r.classList.remove("baris-daerahku"); });
        if (!dk) {
            box.appendChild(teks("p", "Pilih daerahmu untuk melihat posisinya di antara wilayah lain.", "text-sm t-ink2"));
            return;
        }
        var milik = rows.filter(function (r) {
            if (r.dataset.provinsi !== dk.provinsi) return false;
            return !perKab() || !dk.kabupaten_kota || r.dataset.wilayah === dk.kabupaten_kota;
        });
        milik.forEach(function (r) { r.classList.add("baris-daerahku"); });

        if (!milik.length) {
            box.appendChild(teks("p", "Daerahmu tidak punya data untuk pilihan ini.", "text-sm t-ink2"));
        } else if (perKab() && !dk.kabupaten_kota) {
            box.appendChild(teks("p", milik.length + " kabupaten/kota di " + dk.provinsi +
                " disorot di tabel. Pilih satu kabupaten/kota untuk melihat peringkatnya.", "text-sm t-ink2"));
        } else {
            kartuPosisi(milik[0]);
        }

        var links = document.createElement("p");
        links.className = "flex flex-wrap gap-4 mt-2";
        links.appendChild(tautan("Lihat di peta →", p.peta, { komoditas: p.komoditas, bulan: p.periode, provinsi: dk.provinsi }));
        if (dk.kabupaten_kota) {
            links.appendChild(tautan("Lihat tren harian →", p.tren, { komoditas: p.komoditas, provinsi: dk.provinsi, kabupaten_kota: dk.kabupaten_kota }));
        }
        box.appendChild(links);
    });
})();
