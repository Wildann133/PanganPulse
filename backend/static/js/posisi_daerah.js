/* Perbandingan Wilayah: sorot baris "Daerahku" dan ringkas posisinya. Angka dibaca dari tabel yang sudah dirender server. */
(function () {
    "use strict";

    var p = document.getElementById("pilihan").dataset;
    var box = document.getElementById("daerah-posisi");
    var rows = [].slice.call(document.querySelectorAll("#peringkat tbody tr"));
    if (!box) return;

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

    window.Daerahku.pantau(function (dk) {
        box.replaceChildren();
        rows.forEach(function (r) { r.classList.remove("baris-daerahku"); });
        if (!dk) {
            box.appendChild(teks("p", "Pilih daerahmu untuk melihat posisinya di antara wilayah lain.", "text-sm t-ink2"));
            return;
        }
        var perKab = p.level === "kabupaten_kota";
        var milik = rows.filter(function (r) {
            if (r.dataset.provinsi !== dk.provinsi) return false;
            return !perKab || !dk.kabupaten_kota || r.dataset.wilayah === dk.kabupaten_kota;
        });
        milik.forEach(function (r) { r.classList.add("baris-daerahku"); });

        if (!milik.length) {
            box.appendChild(teks("p", "Daerahmu tidak punya data untuk pilihan ini.", "text-sm t-ink2"));
        } else if (perKab && !dk.kabupaten_kota) {
            box.appendChild(teks("p", milik.length + " kabupaten/kota di " + dk.provinsi +
                " disorot di tabel. Pilih satu kabupaten/kota untuk melihat peringkatnya.", "text-sm t-ink2"));
        } else {
            var r = milik[0], selisih = Math.round(Number(r.dataset.selisih));
            var banding = selisih === 0 ? "setara dengan rata-rata" :
                "Rp " + Math.abs(selisih).toLocaleString("id-ID") + (selisih > 0 ? " di atas" : " di bawah") + " rata-rata";
            box.appendChild(teks("p", r.dataset.wilayah + ": peringkat " + r.dataset.peringkat + " dari " + rows.length +
                " (1 = paling mahal), " + r.dataset.harga + ", " + banding + ".", "t-card-title"));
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
