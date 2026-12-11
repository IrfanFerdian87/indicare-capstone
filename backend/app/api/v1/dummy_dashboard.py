"""Halaman web dummy: dashboard monitoring sistem (SIMULASI).

GET /dummy-dashboard menampilkan tabel status simulasi untuk
beberapa nomor contoh, supaya dosen bisa membuka web-nya dan
melihat "sistem" yang dibaca aplikasi Flutter (aplikasi memanggil
GET /system-status/{service_no} dan mendapat data yang sama).

Bukan sistem jaringan nyata: semua nilai diturunkan secara
deterministik dari nomor internet (app/data/simulation.py).
Halaman ini HTML statis yang dirender server (tanpa JavaScript,
tanpa dependensi tambahan).

Parameter query opsional `?no=<12 digit>`: menambahkan satu baris
untuk nomor tersebut di atas tabel (berguna saat demo).
"""
import html
from urllib.parse import quote

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from app.data.paket import dummy_paket_for
from app.data.simulation import simulate_system_status
from app.data.store import data_store, display_name, normalize_service_no
from app.data.tickets_store import (
    GANGGUAN_AKTUAL_CHOICES,
    KELAS_LABELS,
    PENYEBAB_PILIHAN,
    STATUS_FLOW,
    STATUS_LABELS,
    TINDAKAN_PILIHAN,
    ticket_store,
)

router = APIRouter()

# Nomor contoh dari lookup (docs/lookup-cideng.md) + satu nomor
# yang tidak ada di data, untuk menunjukkan status generik.
SAMPLE_NUMBERS = [
    "121510200034",
    "121510200130",
    "121510200195",
    "121510200232",
    "121510200235",
    "122510224324",
    "129999999999",
]


def _row_html(service_no: str, highlight: bool = False) -> str:
    found = service_no in data_store.customers
    entry = data_store.customers.get(service_no, {})
    status = simulate_system_status(service_no, pelanggan_ditemukan=found)
    name = display_name(entry.get("customer_name")) or (
        "Tidak tercatat" if found else "Tidak ditemukan di data Cideng"
    )
    sektor = entry.get("sektor") or "-"
    # SN ONT adalah data ASLI dari master data (baris terakhir
    # pelanggan), bukan nilai simulasi. ODP tidak ada di master data
    # — jadi selalu "Tidak tercatat di data", jangan dikarang.
    sn_ont = entry.get("sn_ont") or "Tidak tercatat di data"
    status_jalur = status["status_jalur"]
    # Paket internet — DATA DUMMY (SIMULASI), diturunkan dari nomor
    # (lihat app/data/paket.py); master data tidak punya kolom paket.
    paket = dummy_paket_for(service_no)
    paket_label = (
        f"{paket['nama']}<br><span class=\"muted\">maks. ±"
        f"{paket['maks_perangkat']} perangkat</span>"
    )
    badge = (
        '<span class="badge ok">Normal</span>'
        if status_jalur == "Normal"
        else '<span class="badge bad">Terganggu</span>'
    )
    redaman = f"{status['redaman_dbm']:.1f}".replace(".", ",")
    sync = f"{status['sinkronisasi_menit_lalu']} menit lalu"
    tr_class = ' class="hl"' if highlight else ""
    return (
        f"<tr{tr_class}>"
        f"<td><code>{html.escape(service_no)}</code></td>"
        f"<td>{html.escape(str(name))}</td>"
        f"<td>{html.escape(str(sektor))}</td>"
        f"<td><code>{html.escape(str(sn_ont))}</code></td>"
        f"<td>{paket_label}</td>"
        f"<td>{badge}</td>"
        f"<td>{redaman} dBm</td>"
        f"<td>{sync}</td>"
        f"<td>Tidak tercatat di data</td>"
        f"</tr>"
    )


_STATUS_BADGE_CLASS = {
    "DITERIMA": "st-diterima",
    "DITUGASKAN": "st-ditugaskan",
    "DALAM_PERJALANAN": "st-jalan",
    "TIBA_DI_LOKASI": "st-tiba",
    "SELESAI": "st-selesai",
    "TERKONFIRMASI": "st-terkonfirmasi",
}


def _chat_box_html(ticket: dict) -> str:
    """Kotak chat satu tiket (teknisi membalas dari panel ini).

    Chat di dalam INDICARE, bukan WhatsApp — nomor HP tidak
    dipertukarkan (privasi). Pesan teknisi masuk lewat form di bawah,
    pesan pelanggan tampil di sini setelah dikirim dari aplikasi.
    """
    messages = ticket.get("pesan", [])
    if not messages:
        msgs = '<p class="muted">Belum ada pesan di laporan ini.</p>'
    else:
        parts = []
        for m in messages:
            who = "Teknisi" if m.get("pengirim") == "teknisi" else "Pelanggan"
            parts.append(
                f'<p><strong>{who}</strong> '
                f'<span class="muted">{html.escape(str(m.get("waktu", "")))}</span><br>'
                f"{html.escape(str(m.get('teks', '')))}</p>"
            )
        msgs = "\n".join(parts)
    tech = ticket.get("teknisi") or {}
    tech_name = html.escape(tech.get("nama") or "Belum ditentukan")
    return f"""
  <div class="chatbox">
    <h3>Chat &mdash; <code>{html.escape(ticket['ticket_id'])}</code>
        (Teknisi: {tech_name})</h3>
    <div class="msgs">{msgs}</div>
    <form action="/dummy-dashboard/message" method="post">
      <input type="hidden" name="ticket_id"
             value="{html.escape(ticket['ticket_id'])}">
      <input type="text" name="teks" maxlength="500"
             placeholder="Tulis pesan sebagai teknisi...">
      <button type="submit" class="small">Kirim sebagai Teknisi</button>
    </form>
  </div>"""


def _photo_box_html(ticket: dict) -> str:
    """Dokumentasi perangkat satu tiket (penggantian modem).

    Menampilkan foto SN ONT lama/baru yang sudah diunggah (dari
    aplikasi atau dari form di bawah ini) + form unggah sebagai
    teknisi. Nomor SN yang diketik ditampilkan supaya SN lama vs
    baru bisa dibandingkan — modem yang diganti pasti SN-nya beda.
    """
    photos = ticket.get("foto", [])
    tid = html.escape(ticket["ticket_id"])
    if not photos:
        items = (
            '<p class="muted">Belum ada foto dokumentasi perangkat.</p>'
        )
    else:
        parts = []
        for p in photos:
            jenis = "SN ONT Lama (sebelum ganti)" if p.get("jenis") == "sn_lama" else "SN ONT Baru (sesudah ganti)"
            sn = html.escape(p.get("sn_tertulis") or "—")
            url = f"/tickets/{ticket['ticket_id']}/photos/{p['nama_file']}"
            parts.append(
                f'<p><strong>{jenis}</strong> — SN yang diketik: '
                f"<code>{sn}</code><br>"
                f'<span class="muted">{html.escape(str(p.get("waktu", "")))}</span><br>'
                f'<a href="{html.escape(url)}" target="_blank">'
                f'<img src="{html.escape(url)}" alt="{jenis}" '
                f'style="max-width:220px;max-height:160px;'
                f'border:1px solid #E4E7EC;border-radius:8px;"></a></p>'
            )
        items = "\n".join(parts)
    return f"""
  <div class="chatbox">
    <h3>Dokumentasi Perangkat &mdash; <code>{tid}</code></h3>
    <div class="msgs">{items}</div>
    <form action="/dummy-dashboard/photo" method="post"
          enctype="multipart/form-data">
      <input type="hidden" name="ticket_id" value="{tid}">
      <select name="jenis">
        <option value="sn_lama">SN ONT Lama (sebelum ganti)</option>
        <option value="sn_baru">SN ONT Baru (sesudah ganti)</option>
      </select>
      <input type="text" name="sn_tertulis" maxlength="32"
             placeholder="Ketik nomor SN (opsional)">
      <input type="file" name="file" accept="image/*">
      <button type="submit" class="small">Unggah Foto</button>
    </form>
  </div>"""


def _close_form_html(ticket: dict) -> str:
    """Form penutupan tiket (teknisi menutup laporan dari panel ini).

    Hanya untuk tiket berstatus TIBA_DI_LOKASI: teknisi memilih
    gangguan aktual yang ditemukan, penyebab dan tindakan (pilih
    cepat atau tulis sendiri), catatan internal (tidak dilihat
    pelanggan), dan namanya. Submit -> POST /dummy-dashboard/close,
    status pindah ke SELESAI + penutupan tercatat. Pelanggan lalu
    mengonfirmasi dari aplikasi seperti biasa.
    """
    tid = html.escape(ticket["ticket_id"])
    tech = ticket.get("teknisi") or {}
    tech_name = html.escape(tech.get("nama") or "")
    kelas = html.escape(ticket.get("kelas") or "")
    gangguan_opts = "\n".join(
        f'<option value="{html.escape(code)}">'
        f"{html.escape(KELAS_LABELS.get(code, code))}</option>"
        for code in GANGGUAN_AKTUAL_CHOICES
    )
    penyebab_opts = "\n".join(
        f'<option value="{html.escape(p)}">{html.escape(p)}</option>'
        for p in PENYEBAB_PILIHAN
    )
    tindakan_opts = "\n".join(
        f'<option value="{html.escape(p)}">{html.escape(p)}</option>'
        for p in TINDAKAN_PILIHAN
    )
    return f"""
  <div class="chatbox">
    <h3>Tutup Laporan &mdash; <code>{tid}</code>
        (tebakan model: {kelas})</h3>
    <p class="muted">Teknisi sudah selesai bekerja di lapangan? Isi
    hasil akhirnya di sini. Yang dilihat pelanggan di riwayat hanya
    gangguan aktual, penyebab, dan tindakan — catatan internal tidak
    dikirim ke aplikasi pelanggan.</p>
    <form action="/dummy-dashboard/close" method="post">
      <input type="hidden" name="ticket_id" value="{tid}">
      <label>Gangguan aktual yang ditemukan<br>
      <select name="gangguan_aktual">{gangguan_opts}</select></label><br>
      <label>Penyebab<br>
      <select name="penyebab">{penyebab_opts}</select></label>
      <input type="text" name="penyebab_lain" maxlength="200"
             placeholder="Atau tulis penyebab sendiri..."><br>
      <label>Tindakan yang dilakukan<br>
      <select name="tindakan">{tindakan_opts}</select></label>
      <input type="text" name="tindakan_lain" maxlength="200"
             placeholder="Atau tulis tindakan sendiri..."><br>
      <label>Catatan internal teknisi (opsional, tidak dilihat pelanggan)<br>
      <input type="text" name="catatan_teknisi" maxlength="500"
             placeholder="Catatan internal..."></label><br>
      <label>Ditutup oleh (nama teknisi)<br>
      <input type="text" name="ditutup_oleh" maxlength="100"
             value="{tech_name}"></label><br>
      <button type="submit" class="small">Tutup Laporan (Selesai)</button>
    </form>
  </div>"""


def _history_section_html() -> str:
    """Riwayat penutupan: semua tiket yang sudah ditutup teknisi.

    Tabel ini membandingkan tebakan model (kelas + confidence) dengan
    gangguan aktual pilihan teknisi — data evaluasi yang jujur buat
    capstone. Riwayat HANYA untuk ditampilkan, BUKAN fitur model
    (aturan anti-sirkular Tahap 3).
    """
    closed = [
        t for t in ticket_store.tickets.values() if t.get("penutupan")
    ]
    closed.sort(
        key=lambda t: t["penutupan"]["waktu_selesai"], reverse=True
    )
    if not closed:
        rows = (
            '<tr><td colspan="7" class="muted">Belum ada laporan yang '
            "ditutup. Tutup laporan dari form penutupan di panel "
            "teknisi di atas (saat status Tiba di Lokasi).</td></tr>"
        )
    else:
        rows = ""
        for t in closed:
            p = t["penutupan"]
            model_label = KELAS_LABELS.get(t["kelas"], t["kelas"])
            conf = t.get("confidence")
            conf_label = f" ({conf:.0%})" if conf is not None else ""
            aktual_label = KELAS_LABELS.get(
                p["gangguan_aktual"], p["gangguan_aktual"]
            )
            cocok = (
                '<span class="badge ok">Sesuai</span>'
                if p["gangguan_aktual"] == t["kelas"]
                else '<span class="badge bad">Beda</span>'
            )
            rows += (
                "<tr>"
                f"<td>{html.escape(str(p['waktu_selesai']))}</td>"
                f"<td><code>{html.escape(t['ticket_id'])}</code><br>"
                f"<code>{html.escape(t['service_no'])}</code></td>"
                f"<td>{html.escape(t.get('customer_name') or 'Tidak tercatat')}</td>"
                f"<td>{html.escape(model_label)}{html.escape(conf_label)}<br>"
                f"&rarr; {html.escape(aktual_label)} {cocok}</td>"
                f"<td>{html.escape(p['penyebab'])}</td>"
                f"<td>{html.escape(p['tindakan'])}</td>"
                f"<td>{html.escape(p.get('ditutup_oleh') or '-')}</td>"
                "</tr>"
            )
    return f"""
  <section id="riwayat">
    <h2>Riwayat Penutupan — Histori Perbaikan (Simulasi Demo)</h2>
    <p>Semua laporan yang sudah ditutup teknisi. Kolom "Model &rarr;
    Aktual" membandingkan tebakan model saat laporan dibuat dengan
    gangguan aktual yang ditemukan teknisi di lapangan — <strong>data
    evaluasi yang jujur</strong> buat capstone (kalau beda, berarti
    model salah menebak). Riwayat ini <strong>hanya untuk
    ditampilkan</strong>: penyebab akhir dan tindakan teknisi
    <strong>bukan</strong> fitur training model (aturan anti-sirkular
    Tahap 3). Pelanggan melihat versi ringkasnya di aplikasi
    (gangguan, penyebab, tindakan — tanpa catatan internal).</p>
    <table>
      <tr><th>Waktu Selesai</th><th>Tiket / No. Internet</th>
          <th>Pelanggan</th><th>Model &rarr; Aktual</th>
          <th>Penyebab</th><th>Tindakan</th><th>Ditutup Oleh</th></tr>
      {rows}
    </table>
  </section>"""


def _ticket_section_html() -> str:
    """Daftar tiket + tombol majukan status (panel teknisi SIMULASI).

    Ini peran "teknisi" saat demo: tombol di sini yang memajukan
    progres tiket, seolah-olah teknisi memperbarui statusnya.
    BUKAN aplikasi teknisi asli — panel simulasi untuk demo.
    """
    tickets = sorted(
        ticket_store.tickets.values(),
        key=lambda t: t["dibuat_pada"],
        reverse=True,
    )
    chat_boxes = "\n".join(_chat_box_html(t) for t in tickets)
    photo_boxes = "\n".join(_photo_box_html(t) for t in tickets)
    close_forms = "\n".join(
        _close_form_html(t) for t in tickets if t["status"] == "TIBA_DI_LOKASI"
    )
    if not tickets:
        rows = (
            '<tr><td colspan="6" class="muted">Belum ada laporan. '
            "Buat laporan dari aplikasi Flutter (tombol "
            '"Buat Laporan &amp; Lacak" di langkah Penanganan).</td></tr>'
        )
    else:
        rows = ""
        for t in tickets:
            tech = t.get("teknisi") or {}
            tech_label = html.escape(tech.get("nama") or "Belum ditentukan")
            status = t["status"]
            badge = (
                f'<span class="badge {_STATUS_BADGE_CLASS.get(status, "")}">'
                f"{STATUS_LABELS.get(status, status)}</span>"
            )
            next_status = ticket_store.next_status(t["ticket_id"])
            if next_status is None:
                action = '<span class="muted">Tertutup</span>'
            elif next_status == "TERKONFIRMASI":
                # Konfirmasi hanya boleh dari pelanggan (di aplikasi),
                # bukan dari panel teknisi.
                action = (
                    '<span class="muted">Menunggu konfirmasi '
                    "pelanggan</span>"
                )
            elif next_status == "SELESAI":
                # Penutupan butuh isian (gangguan aktual, penyebab,
                # tindakan) — jadi bukan tombol "Majukan" biasa, tapi
                # form penutupan di bawah tabel.
                action = (
                    '<span class="muted">Isi form penutupan di bawah</span>'
                )
            else:
                action = (
                    '<form action="/dummy-dashboard/advance" method="post" '
                    'style="margin:0">'
                    f'<input type="hidden" name="ticket_id" '
                    f'value="{html.escape(t["ticket_id"])}">'
                    f'<input type="hidden" name="target_status" '
                    f'value="{html.escape(next_status)}">'
                    '<button type="submit" class="small">Majukan: '
                    f'{STATUS_LABELS[next_status]}</button>'
                    "</form>"
                )
            rows += (
                "<tr>"
                f"<td><code>{html.escape(t['ticket_id'])}</code></td>"
                f"<td><code>{html.escape(t['service_no'])}</code><br>"
                f"{html.escape(t.get('customer_name') or 'Tidak tercatat')}</td>"
                f"<td>{html.escape(t['kelas'])}</td>"
                f"<td>{tech_label}</td>"
                f"<td>{badge}</td>"
                f"<td>{action}</td>"
                "</tr>"
            )
    return f"""
  <section id="tiket">
    <h2>Panel Teknisi — Daftar Laporan (Simulasi Demo)</h2>
    <p>Panel ini memerankan <strong>teknisi</strong> saat demo: tombol
    "Majukan" mengubah status tiket seolah-olah teknisi memperbarui
    progresnya di lapangan. <strong>Bukan aplikasi teknisi asli</strong>
    — panel simulasi untuk demo. Pelanggan melihat perubahan yang sama
    di aplikasi lewat tombol refresh di layar Lacak Laporan. Di bawah
    tabel, tiap laporan punya <strong>kotak chat</strong>: teknisi
    membalas pesan pelanggan dari sini — chat di dalam INDICARE, bukan
    WhatsApp, supaya nomor HP tidak dipertukarkan.</p>
    <table>
      <tr><th>No. Tiket</th><th>Pelanggan</th><th>Gangguan</th>
          <th>Teknisi</th><th>Status</th><th>Perbarui Status</th></tr>
      {rows}
    </table>
    {close_forms}
    {chat_boxes}
    {photo_boxes}
    <p class="muted">Urutan status yang diizinkan: Diterima &rarr;
    Ditugaskan &rarr; Dalam Perjalanan &rarr; Tiba di Lokasi &rarr;
    Selesai &rarr; Terkonfirmasi Teratasi. Status tidak bisa lompat —
    tombol hanya menawarkan satu langkah berikutnya. Langkah terakhir
    (Terkonfirmasi) hanya bisa dilakukan pelanggan dari aplikasi,
    setelah menjawab "Apakah gangguan sudah teratasi?" — kalau
    pelanggan menjawab belum, status kembali ke Dalam Perjalanan.</p>
  </section>"""


def render_dashboard(
    extra_no: str | None, invalid_no: bool, ticket_error: str | None = None
) -> str:
    rows = []
    if extra_no:
        rows.append(_row_html(extra_no, highlight=True))
    for number in SAMPLE_NUMBERS:
        if number != extra_no:
            rows.append(_row_html(number))
    note = ""
    if invalid_no:
        note = (
            '<p class="warn">Nomor yang dimasukkan bukan 12 digit angka — '
            "tampilkan nomor internet 12 digit, bukan nomor telepon.</p>"
        )
    ticket_note = ""
    if ticket_error:
        ticket_note = (
            '<p class="warn">Status tiket tidak bisa diubah: '
            f"{html.escape(ticket_error)}</p>"
        )
    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>INDICARE — Dashboard Monitoring Sistem (Dummy)</title>
<style>
  body {{ font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
         margin: 0; background: #F6F7F9; color: #1A2027; }}
  header {{ background: #12263A; color: #fff; padding: 20px 24px; }}
  header h1 {{ margin: 0; font-size: 20px; }}
  header p {{ margin: 4px 0 0; color: #CBD5E1; font-size: 13px; }}
  .banner {{ background: #E4002B; color: #fff; padding: 12px 24px;
            font-weight: 700; font-size: 15px; }}
  main {{ max-width: 960px; margin: 0 auto; padding: 20px 24px 40px; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff;
          border: 1px solid #E4E7EC; }}
  th, td {{ padding: 10px 12px; text-align: left; font-size: 14px;
           border-bottom: 1px solid #E4E7EC; }}
  th {{ background: #12263A; color: #fff; }}
  tr.hl td {{ background: #FFF4E5; }}
  .badge {{ display: inline-block; padding: 2px 10px; border-radius: 20px;
           font-size: 12px; font-weight: 700; color: #fff; }}
  .badge.ok {{ background: #128C4A; }}
  .badge.bad {{ background: #E4002B; }}
  code {{ font-size: 13px; }}
  form {{ margin: 16px 0; }}
  input {{ padding: 9px 12px; font-size: 14px; border: 1px solid #D0D5DD;
          border-radius: 8px; width: 220px; }}
  button {{ padding: 9px 16px; font-size: 14px; font-weight: 700;
           background: #E4002B; color: #fff; border: none;
           border-radius: 8px; cursor: pointer; }}
  section {{ background: #fff; border: 1px solid #E4E7EC; border-radius: 12px;
            padding: 16px 20px; margin-top: 20px; }}
  section h2 {{ margin: 0 0 8px; font-size: 16px; }}
  section p, section li {{ font-size: 14px; line-height: 1.6; color: #344054; }}
  pre {{ background: #F6F7F9; border: 1px solid #E4E7EC; border-radius: 8px;
       padding: 12px; overflow-x: auto; font-size: 12.5px; }}
  .warn {{ color: #B42318; font-weight: 700; }}
  .muted {{ color: #667085; font-size: 13px; }}
  .badge.st-diterima {{ background: #667085; }}
  .badge.st-ditugaskan {{ background: #175CD3; }}
  .badge.st-jalan {{ background: #B54708; }}
  .badge.st-tiba {{ background: #6941C6; }}
  .badge.st-selesai {{ background: #128C4A; }}
  .badge.st-terkonfirmasi {{ background: #027A48; }}
  button.small {{ padding: 6px 12px; font-size: 12.5px; }}
  select {{ padding: 9px 12px; font-size: 14px; border: 1px solid #D0D5DD;
          border-radius: 8px; }}
  .chatbox {{ border: 1px solid #E4E7EC; border-radius: 8px;
             padding: 12px 16px; margin-top: 12px; background: #F6F7F9; }}
  .chatbox h3 {{ margin: 0 0 8px; font-size: 14px; }}
  .chatbox .msgs p {{ margin: 6px 0; font-size: 13.5px; }}
  .chatbox form {{ display: flex; gap: 8px; margin: 10px 0 0; }}
  .chatbox input {{ flex: 1; }}
</style>
</head>
<body>
<header>
  <h1>INDICARE — Dashboard Monitoring Sistem</h1>
  <p>Area Cideng &middot; sumber data simulasi untuk aplikasi Flutter</p>
</header>
<div class="banner">SIMULASI &mdash; bukan sistem jaringan nyata. Data contoh untuk demo.</div>
<main>
  <form action="/dummy-dashboard" method="get">
    <input type="text" name="no" maxlength="12" inputmode="numeric"
           placeholder="Cek nomor internet, mis. 121510200034">
    <button type="submit">Cek Status</button>
  </form>
  {note}
  <table>
    <tr><th>Nomor Internet</th><th>Pelanggan</th><th>Sektor</th>
        <th>SN ONT</th><th>Paket (SIMULASI)</th><th>Status Jalur</th><th>Redaman</th>
        <th>Sinkronisasi</th><th>ODP Terdekat</th></tr>
    {''.join(rows)}
  </table>
  <p class="muted">Nilai status, redaman, dan sinkronisasi diturunkan secara
  deterministik dari nomor internet (hash SHA-256), jadi nomor yang sama
  selalu menampilkan nilai yang sama. <strong>SN ONT adalah data asli
  dari master data</strong> (bukan simulasi) — kalau kosong berarti
  tidak tercatat di data. ODP terdekat selalu "Tidak tercatat di data"
  karena dataset yang dipakai tidak punya data ODP (tidak ada kolom
  ODP di master data). <strong>Paket internet juga data contoh
  (SIMULASI)</strong> — master data tidak punya kolom paket/kecepatan,
  dan angka "maks. perangkat" adalah perkiraan praktis, bukan
  spesifikasi resmi.</p>
  {ticket_note}
  {_ticket_section_html()}
  {_history_section_html()}
  <section>
    <h2>Bagaimana aplikasi membaca data ini</h2>
    <p>Aplikasi Flutter memanggil endpoint yang sama untuk satu nomor:</p>
    <pre>GET /system-status/{{service_no}}</pre>
    <p>Contoh respons:</p>
    <pre>{{
  "service_no": "121510200034",
  "label": "SIMULASI",
  "status_jalur": "Normal",
  "odp_terdekat": null,
  "redaman_dbm": -20.1,
  "sinkronisasi_menit_lalu": 23,
  "simulated_at": "2026-12-10T05:12:16+00:00",
  "pelanggan_ditemukan": true,
  "sn_ont": "ZTEGDD2257FA",
  "catatan": "SIMULASI &mdash; data contoh untuk demo, bukan pengukuran jaringan nyata. ..."
}}</pre>
  <p class="muted"><strong>sn_ont</strong> di atas adalah data asli dari
  master data (bukan simulasi) — ODP tetap null karena tidak ada data
  ODP di dataset.</p>
  </section>
  <section>
    <h2>Kenapa simulasi?</h2>
    <p>Akses ke sistem jaringan/assurance asli tidak boleh dilakukan di
    capstone ini (larangan perusahaan; akses asli butuh VPN GlobalProtect
    yang harus aktif terus). Arsitektur ini sengaja dibuat supaya nanti
    tinggal mengganti endpoint dummy ini dengan endpoint sistem asli
    (kontrak respons sama) begitu ada otorisasi perusahaan dan
    GlobalProtect — tanpa mengubah aplikasi. Tidak ada klaim bahwa data
    di halaman ini adalah pengukuran jaringan nyata.</p>
  </section>
</main>
</body>
</html>"""


@router.get("/dummy-dashboard", response_class=HTMLResponse)
def dummy_dashboard(
    no: str | None = None, ticket_error: str | None = None
) -> str:
    extra_no = None
    invalid_no = False
    if no:
        normalized = normalize_service_no(no)
        if normalized is None:
            invalid_no = True
        else:
            extra_no = normalized
    return render_dashboard(extra_no, invalid_no, ticket_error)


@router.post("/dummy-dashboard/advance")
def dummy_dashboard_advance(
    ticket_id: str = Form(...), target_status: str = Form(...)
):
    """Tombol "Majukan" di panel teknisi: pindah ke status berikutnya.

    Aturan sama seperti PATCH /tickets/{id}/status — tidak boleh
    lompat. Setelah itu kembali ke dashboard (redirect 303).
    """
    tid = (ticket_id or "").strip().upper()
    target = (target_status or "").strip().upper()
    _, error = ticket_store.advance(tid, target)
    if error == "not_found":
        msg = "laporan tidak ditemukan"
    elif error == "invalid_status":
        msg = "status tidak dikenal"
    elif error == "skip_not_allowed":
        msg = "status tidak boleh lompat"
    else:
        msg = None
    url = "/dummy-dashboard#tiket"
    if msg:
        url = f"/dummy-dashboard?ticket_error={quote(msg)}#tiket"
    return RedirectResponse(url=url, status_code=303)


@router.post("/dummy-dashboard/close")
def dummy_dashboard_close(
    ticket_id: str = Form(...),
    gangguan_aktual: str = Form(...),
    penyebab: str = Form(...),
    penyebab_lain: str | None = Form(None),
    tindakan: str = Form(...),
    tindakan_lain: str | None = Form(None),
    catatan_teknisi: str | None = Form(None),
    ditutup_oleh: str = Form(...),
):
    """Form penutupan di panel teknisi: tutup laporan (TIBA_DI_LOKASI
    -> SELESAI) + catat hasil akhirnya.

    Kalau kolom "tulis sendiri" diisi, isinya yang dipakai (mengalahkan
    pilihan cepat). Kalau pilihan cepatnya "Lainnya" tapi tidak ada
    tulisan sendiri, ditolak. Setelah itu kembali ke dashboard
    (redirect 303).
    """
    tid = (ticket_id or "").strip().upper()
    sebab = (penyebab_lain or "").strip() or (penyebab or "").strip()
    laku = (tindakan_lain or "").strip() or (tindakan or "").strip()
    if not sebab:
        msg = "pilih penyebab atau tulis sendiri"
    elif not laku:
        msg = "pilih tindakan atau tulis sendiri"
    else:
        _, error = ticket_store.close(
            tid,
            gangguan_aktual,
            sebab,
            laku,
            catatan_teknisi,
            ditutup_oleh,
        )
        if error == "not_found":
            msg = "laporan tidak ditemukan"
        elif error == "not_tiba":
            msg = "tiket hanya bisa ditutup saat status Tiba di Lokasi"
        elif error == "invalid_gangguan":
            msg = "gangguan aktual tidak dikenal"
        elif error == "empty_field":
            msg = "penyebab, tindakan, dan nama teknisi tidak boleh kosong"
        elif error == "too_long":
            msg = "ada teks penutupan yang melewati batas panjang"
        else:
            msg = None
    url = "/dummy-dashboard#tiket"
    if msg:
        url = f"/dummy-dashboard?ticket_error={quote(msg)}#tiket"
    return RedirectResponse(url=url, status_code=303)


@router.post("/dummy-dashboard/message")
def dummy_dashboard_message(
    ticket_id: str = Form(...), teks: str = Form(...)
):
    """Kotak chat di panel teknisi: kirim pesan sebagai teknisi.

    Pesan masuk ke tiket yang sama dengan yang dibaca aplikasi
    (GET /tickets/{id}/messages), jadi pelanggan melihat balasan
    ini setelah refresh/polling di layar chat. Setelah itu kembali
    ke dashboard (redirect 303).
    """
    tid = (ticket_id or "").strip().upper()
    text = (teks or "").strip()
    if not text:
        msg = "pesan tidak boleh kosong"
    elif ticket_store.get(tid) is None:
        msg = "laporan tidak ditemukan"
    elif ticket_store.add_message(tid, "teknisi", text) is None:
        msg = "laporan tidak ditemukan"
    else:
        msg = None
    url = "/dummy-dashboard#tiket"
    if msg:
        url = f"/dummy-dashboard?ticket_error={quote(msg)}#tiket"
    return RedirectResponse(url=url, status_code=303)


@router.post("/dummy-dashboard/photo")
async def dummy_dashboard_photo(
    ticket_id: str = Form(...),
    jenis: str = Form(...),
    sn_tertulis: str | None = Form(None),
    file: UploadFile = File(...),
):
    """Form unggah foto di panel teknisi: foto SN ONT lama/baru.

    Aturan sama seperti POST /tickets/{ticket_id}/photos (jenis
    "sn_lama"/"sn_baru", file gambar maks 5 MB). Setelah itu kembali
    ke dashboard (redirect 303).
    """
    tid = (ticket_id or "").strip().upper()
    content = await file.read()
    _, error = ticket_store.save_photo(
        tid,
        (jenis or "").strip().lower(),
        sn_tertulis,
        content,
        file.filename or "foto",
        file.content_type,
    )
    if error == "not_found":
        msg = "laporan tidak ditemukan"
    elif error == "bad_jenis":
        msg = 'jenis foto harus "sn_lama" atau "sn_baru"'
    elif error == "not_image":
        msg = "file harus berupa gambar (JPG/PNG)"
    elif error == "too_large":
        msg = "ukuran foto maksimal 5 MB"
    else:
        msg = None
    url = "/dummy-dashboard#tiket"
    if msg:
        url = f"/dummy-dashboard?ticket_error={quote(msg)}#tiket"
    return RedirectResponse(url=url, status_code=303)
