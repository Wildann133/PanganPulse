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
    function kartuPosisi(r, tujuan) {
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
        tujuan.appendChild(teks("p", p.nama + " di " + r.dataset.wilayah, "text-sm t-ink2"));
        tujuan.appendChild(teks("p", r.dataset.harga, "t-h1 num"));
        tujuan.appendChild(teks("p", bulat === 0 ? "Sama dengan harga rata-rata" :
            "Rp " + bulat.toLocaleString("id-ID") + (selisih > 0 ? " lebih mahal" : " lebih murah") + " dari rata-rata",
            "t-card-title " + (bulat === 0 ? "" : selisih > 0 ? "up" : "down")));
        tujuan.appendChild(teks("p", urutan, "text-sm t-ink2"));
    }

    function rupiah(n) { return "Rp" + Math.round(n).toLocaleString("id-ID"); }

    // "Wajar atau tidak" untuk daerah pengguna (dari data gold).
    function vonis(h, wilayah) {
        var d = h.data, isi = document.createDocumentFragment();
        var label = teks("p", "", "mt-1");
        label.appendChild(teks("span", d.label.charAt(0).toUpperCase() + d.label.slice(1), "badge badge-" + d.label));
        if (d.naik_tajam) label.appendChild(teks("span", "Naik tajam", "badge badge-mahal ml-2"));
        isi.appendChild(label);
        isi.appendChild(teks("p", rupiah(d.harga), "t-h1 num mt-1"));
        isi.appendChild(teks("p", h.kalimat));
        isi.appendChild(teks("p", "Harga tengah " + (h.kabupaten_kota ? "provinsi " : "nasional ") + rupiah(d.median_pembanding) +
            " · rata-rata 3 bulan " + rupiah(d.rata3), "text-sm t-ink2 num"));
        if (!h.lengkap) isi.appendChild(teks("p", "Bulan ini belum lengkap, angkanya masih bisa berubah.", "text-xs t-muted"));
        if (h.cakupan_tipis) isi.appendChild(teks("p", "Hanya " + d.n_kabkota + " kabupaten/kota di provinsi ini yang melapor.", "text-xs t-muted"));
        isi.appendChild(teks("p", "Wajar = selisih paling banyak 10% dari harga tengah (batas pilihan tim, bukan harga resmi). " +
            "Harga tengah: setengah wilayah lebih murah, setengahnya lebih mahal.", "text-xs t-muted mt-1"));
        var form = document.getElementById("umpan-balik").content.cloneNode(true);
        form.querySelector("[name=komoditas]").value = p.komoditas;
        form.querySelector("[name=wilayah]").value = wilayah;
        form.querySelector("[name=periode]").value = p.periode;
        isi.appendChild(form);
        return isi;
    }

    // Kartu lama tampil dulu; diganti vonis bila data gold tersedia (bila belum, kartu lama tetap ada).
    var urutanMuat = 0;
    function muatVonis(dk, ringkas) {
        var nomor = ++urutanMuat;
        var wilayah = dk.provinsi + (dk.kabupaten_kota ? "|" + dk.kabupaten_kota : "");
        var q = new URLSearchParams({ komoditas: p.komoditas, wilayah: wilayah, periode: p.periode });
        fetch(p.api + "?" + q.toString())
            .then(function (r) { return r.ok ? r.json() : null; })
            .then(function (h) {
                if (h && h.tersedia && nomor === urutanMuat) ringkas.replaceChildren(vonis(h, wilayah));
            })
            .catch(function () { /* kartu lama tetap dipakai */ });
    }

    window.Daerahku.pantau(function (dk) {
        urutanMuat++;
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

        var ringkas = document.createElement("div");
        box.appendChild(ringkas);
        if (!milik.length) {
            ringkas.appendChild(teks("p", "Daerahmu tidak punya data untuk pilihan ini.", "text-sm t-ink2"));
        } else if (perKab() && !dk.kabupaten_kota) {
            ringkas.appendChild(teks("p", milik.length + " kabupaten/kota di " + dk.provinsi +
                " disorot di tabel. Pilih satu kabupaten/kota untuk melihat peringkatnya.", "text-sm t-ink2"));
        } else {
            kartuPosisi(milik[0], ringkas);
        }

        muatVonis(dk, ringkas);

        var links = document.createElement("p");
        links.className = "flex flex-wrap gap-4 mt-2";
        links.appendChild(tautan("Lihat di peta →", p.peta, { komoditas: p.komoditas, bulan: p.periode, provinsi: dk.provinsi }));
        if (dk.kabupaten_kota) {
            links.appendChild(tautan("Lihat tren harian →", p.tren, { komoditas: p.komoditas, provinsi: dk.provinsi, kabupaten_kota: dk.kabupaten_kota }));
        }
        box.appendChild(links);
    });
})();
