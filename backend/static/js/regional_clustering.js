/* Peta Klaster Harga: membaca monthly.json (hasil klaster) dan provinces.geojson, lalu menggambar peta SVG. */
(function () {
    "use strict";

    var root = document.getElementById("rc-root");
    var SVG_NS = "http://www.w3.org/2000/svg";
    var LABELS = ["Termasuk murah", "Sedang", "Termasuk mahal", "Data kurang"];
    var NO_DATA = 3;

    function $(id) { return document.getElementById(id); }
    var el = {
        commodity: $("rc-commodity"), month: $("rc-month"), model: $("rc-model"), province: $("rc-province"),
        source: $("rc-source"), map: $("rc-map"), counts: $("rc-counts"), summary: $("rc-summary"),
        detailTitle: $("rc-detail-title"), detail: $("rc-detail"), error: $("rc-error"),
        score: $("rc-score"), papua: $("rc-papua")
    };

    // "DAERAH ISTIMEWA YOGYAKARTA" (peta) dan "DI Yogyakarta" (data) harus berujung pada kunci yang sama.
    function key(name) {
        return name.toUpperCase().replace(/\./g, "").replace("DAERAH ISTIMEWA", "DI").trim();
    }
    function rupiah(n) { return "Rp " + Number(n).toLocaleString("id-ID", { maximumFractionDigits: 0 }); }
    function number(n) { return Number(n).toLocaleString("id-ID", { maximumFractionDigits: 1 }); }
    function fetchJson(url) {
        return fetch(url).then(function (r) {
            if (!r.ok) { throw new Error(String(r.status)); }
            return r.json();
        });
    }
    function fill(select, values) {
        select.replaceChildren();
        values.forEach(function (v) { select.add(new Option(v, v)); });
    }

    Promise.all([fetchJson(root.dataset.urlData), fetchJson(root.dataset.urlGeo)])
        .then(function (loaded) { start(loaded[0], loaded[1]); })
        .catch(function () {
            el.error.hidden = false;
            el.error.textContent = "Data peta gagal dimuat. Pastikan berkas di static/regional_clustering/ tersedia.";
            el.summary.textContent = "";
            $("benchmark-coverage").textContent = "Data pembanding gagal dimuat.";
        });

    const benchmarkRupiah = new Intl.NumberFormat('id-ID', {
      style: 'currency', currency: 'IDR', maximumFractionDigits: 2, minimumFractionDigits: 0
    });
    function drawBenchmark(rows) {
      const prices = rows.map(row => row.price).filter(Number.isFinite).sort((a, b) => a - b);
      const count = prices.length;
      const middle = Math.floor(count / 2);
      const mean = count ? prices.reduce((sum, price) => sum + price, 0) / count : null;
      const median = !count ? null : count % 2 ? prices[middle] : (prices[middle - 1] + prices[middle]) / 2;
      $('benchmark-mean').textContent = count ? benchmarkRupiah.format(mean) : '—';
      $('benchmark-median').textContent = count ? benchmarkRupiah.format(median) : '—';
      $('benchmark-coverage').textContent = count
        ? 'Dihitung dari median harga masing-masing ' + count + ' provinsi yang memiliki data pada periode ini.'
        : 'Tidak ada harga provinsi untuk komoditas dan periode ini.';
    }

    function start(data, geo) {
        // Baris berbentuk larik agar berkas kecil; ubah jadi objek berdasarkan daftar kolom.
        var rows = data.rows.map(function (r) {
            var o = {};
            data.columns.forEach(function (c, i) { o[c] = r[i]; });
            return o;
        });

        fill(el.commodity, Object.keys(data.commodities).sort());
        [].forEach.call(el.commodity.options, function (o) { o.text = window.namaKomoditas(o.value); });
        fill(el.month, data.months);
        fill(el.model, data.models);
        el.month.value = data.latest_month;

        var countValues = LABELS.map(function (label, index) {
            var card = document.createElement("div");
            card.className = "card";
            var title = document.createElement("p");
            title.className = "label";
            var swatch = document.createElement("span");
            swatch.className = "rc-swatch";
            swatch.style.backgroundColor = "var(--cl-" + index + ")";
            swatch.setAttribute("aria-hidden", "true");
            title.append(swatch, label);
            var value = document.createElement("strong");
            value.className = "t-kpi num";
            var unit = document.createElement("span");
            unit.className = "text-sm t-ink2";
            unit.textContent = " provinsi";
            var range = document.createElement("p");
            range.className = "text-xs t-ink2";
            card.append(title, value, unit, range);
            el.counts.append(card);
            return { value: value, range: range };
        });
        var milikku = null; // kunci provinsi "Daerahku"

        // Gambar provinsi
        var shapes = new Map();
        var features = geo.features.slice().sort(function (a, b) {
            return a.properties.PROVINSI.localeCompare(b.properties.PROVINSI);
        });
        features.forEach(function (f) {
            var name = f.properties.PROVINSI, id = key(name), g = f.geometry;
            var rings = (g.type === "Polygon" ? [g.coordinates] : g.coordinates).flat();
            var path = document.createElementNS(SVG_NS, "path");
            path.setAttribute("d", rings.map(function (ring) {
                return ring.map(function (pt, i) {
                    return (i ? "L" : "M") + ((pt[0] - 94) * 21.4).toFixed(2) + " " + ((6.7 - pt[1]) * 21.4).toFixed(2);
                }).join("") + "Z";
            }).join(""));
            path.setAttribute("tabindex", "0");
            path.setAttribute("role", "button");
            path.append(document.createElementNS(SVG_NS, "title"));
            path.addEventListener("click", function () { choose(id); });
            path.addEventListener("keydown", function (ev) {
                if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); choose(id); }
            });
            el.map.append(path);
            el.province.add(new Option(name, id));
            shapes.set(id, { path: path, name: name });
        });

        function choose(id) { el.province.value = id; draw(); }

        function level(row, model) {
            if (!row) { return NO_DATA; }
            var v = row[model];
            return v === null || v === undefined ? NO_DATA : v;
        }

        function draw() {
            var commodity = el.commodity.value, month = el.month.value, model = el.model.value;
            var info = data.commodities[commodity];
            var monthRows = rows.filter(function (r) { return r.commodity === commodity && r.month === month; });
            drawBenchmark(monthRows);
            var lookup = new Map(monthRows.map(function (r) { return [key(r.province), r]; }));

            var counts = [0, 0, 0, 0];
            shapes.forEach(function (shape, id) {
                var row = lookup.get(id), lvl = level(row, model);
                counts[lvl] += 1;
                shape.path.setAttribute("class", "rc-fill-" + lvl + (id === milikku ? " is-mine" : "") + (id === el.province.value ? " is-selected" : ""));
                var tip = shape.name + (id === milikku ? " (daerahmu)" : "") + " · " + LABELS[lvl];
                if (row) { tip += " · " + rupiah(row.price) + " · indeks " + number(row.ratio); }
                shape.path.firstChild.textContent = tip;
                shape.path.setAttribute("aria-label", tip);
            });

            // Nama komoditas pada file sumber untuk tahun bulan terpilih (pipeline menyamakan nama antartahun).
            var sourceName = info.sourceNames && info.sourceNames[month.slice(0, 4)];
            el.source.textContent = !monthRows.length ? "Tidak ada observasi untuk bulan ini."
                : sourceName ? "Nama pada sumber: " + sourceName : "";

            countValues.forEach(function (item, i) { item.value.textContent = counts[i]; });
            // Rentang indeks tiap klaster pada bulan dan komoditas terpilih.
            countValues.forEach(function (item, i) {
                var r = monthRows.filter(function (x) { return level(x, model) === i; }).map(function (x) { return x.ratio; });
                var lo = number(Math.min.apply(null, r)), hi = number(Math.max.apply(null, r));
                item.range.textContent = i === NO_DATA || !r.length ? "" : " (indeks " + (lo === hi ? lo : lo + "–" + hi) + ")";
            });

            var score = info.scores[model];
            el.score.textContent = score !== undefined ? "Skor silhouette " + model + " untuk komoditas ini: " + score : "";
            el.summary.textContent = (shapes.size - counts[NO_DATA]) + "/" + shapes.size + " provinsi berklaster";

            var sel = shapes.get(el.province.value);
            var row = lookup.get(el.province.value);
            el.detailTitle.textContent = sel ? sel.name : "Detail provinsi";
            if (!sel) {
                el.detail.textContent = "Pilih provinsi pada peta atau dari daftar.";
            } else if (!row) {
                el.detail.textContent = "Tidak ada observasi untuk pilihan ini.";
            } else {
                var beda = Math.round(row.ratio - 100);
                el.detail.textContent = LABELS[level(row, model)] + ". Harga tengah " + rupiah(row.price) + ", " +
                    (beda === 0 ? "setara dengan provinsi pada umumnya"
                        : Math.abs(beda) + "% lebih " + (beda > 0 ? "mahal" : "murah") + " daripada provinsi pada umumnya") +
                    " (indeks " + number(row.ratio) + "). Dihitung dari " + row.regions + " kabupaten/kota.";
            }

            var papua = sel && /PAPUA/.test(el.province.value);
            el.papua.hidden = !papua;
            el.papua.textContent = papua ? "Baca dengan hati-hati: tiap provinsi di Papua hanya punya sedikit kabupaten/kota" +
                (row ? " (bulan ini dihitung dari " + row.regions + ")" : "") +
                ", jadi satu atau dua daerah bisa banyak mengubah angkanya. Data ini juga tidak mencatat ongkos kirim, " +
                "sehingga belum bisa menjelaskan mengapa harganya berbeda." : "";;
        }

        function onCommodityChange() {
            var months = data.commodities[el.commodity.value].months;
            if (months.indexOf(el.month.value) === -1) { el.month.value = months[months.length - 1]; }
            draw();
        }

        // Tautan dari halaman lain: ?komoditas=...&bulan=...&provinsi=...
        var query = new URLSearchParams(location.search);
        var minta = query.get("komoditas");
        var tidakAda = !!minta && !data.commodities[minta];
        if (data.commodities[minta]) { el.commodity.value = minta; }
        if (data.months.indexOf(query.get("bulan")) !== -1) { el.month.value = query.get("bulan"); }
        var dariTautan = key(query.get("provinsi") || "");

        window.Daerahku.pantau(function (dk) {
            milikku = dk && shapes.has(key(dk.provinsi)) ? key(dk.provinsi) : null;
            el.province.value = milikku || "";
            draw();
        });
        if (shapes.has(dariTautan)) { el.province.value = dariTautan; }

        el.commodity.addEventListener("change", onCommodityChange);
        [el.month, el.model, el.province].forEach(function (c) { c.addEventListener("change", draw); });
        onCommodityChange();
        el.counts.hidden = false;
        if (tidakAda) {
            el.source.textContent = minta + " tidak tersedia di peta (hanya komoditas yang tercatat di 2025 dan 2026). " +
                "Menampilkan " + el.commodity.value + ".";
        }
    }
})();
