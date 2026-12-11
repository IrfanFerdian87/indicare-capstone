// INDICARE — Aplikasi Mobile Klasifikasi dan Penanganan Gangguan IndiHome.
//
// Alur 4 langkah sesuai SOP (Cideng saja):
//   1. Nomor Internet — pelanggan memasukkan nomor internet 12 digit,
//      aplikasi memverifikasi lewat GET /customer (nama, alamat,
//      sektor, teknisi terakhir). Nomor yang tidak ketemu tetap bisa
//      lanjut dengan alamat yang diketik manual.
//   2. Keluhan — chat seperti biasa, POST /predict, kartu klasifikasi
//      + panduan penanganan awal dari Random Forest v1.
//   3. Lokasi — konfirmasi alamat perbaikan (dari lookup, bisa diedit).
//   4. Penanganan — TRIASE dulu: panel "Pemeriksaan Sistem"
//      (SIMULASI — data dummy dari GET /system-status, BUKAN
//      pengukuran jaringan nyata; data yang sama tampil di halaman
//      web dummy GET /dummy-dashboard) + panduan jarak jauh (restart
//      ONT, cek perangkat, cek lampu LOS, dst. dari guidance API)
//      + pertanyaan konfirmasi "Apakah sudah dicoba dan gangguan
//      masih ada?". Kalau sudah teratasi -> laporan selesai tanpa
//      kunjungan teknisi. Kalau masih ada gangguan -> penugasan
//      teknisi + tombol "Buat Laporan & Lacak" (POST /tickets) ->
//      layar Lacak Laporan dengan timeline progres 6 status
//      (DITERIMA -> ... -> SELESAI -> TERKONFIRMASI). Setelah SELESAI,
//      pelanggan ditanya "Apakah gangguan sudah teratasi?" — Ya ->
//      TERKONFIRMASI (tiket tertutup); Belum -> kembali ke
//      DALAM_PERJALANAN + pesan otomatis di chat. Layar Lacak Laporan
//      selalu mengambil data tiket segar dari server saat dibuka
//      (bukan data lokal yang dioper layar sebelumnya). Ada seksi
//      "Dokumentasi Perangkat": foto SN ONT lama (sebelum ganti) dan
//      SN ONT baru (sesudah ganti) + nomor SN yang diketik, supaya
//      SN lama vs baru bisa dibandingkan.
//      Teknisi dan pelanggan chat DI DALAM aplikasi (layar Chat
//      dengan Teknisi, POST/GET /tickets/{id}/messages, polling) —
//      BUKAN WhatsApp, demi privasi: nomor HP tidak ditampilkan
//      dan tidak dipertukarkan. Tombol "Lacak Laporan" di langkah 1
//      membuka layar yang sama dari nomor tiket (GET /tickets/{id}).
//      RIWAYAT: teknisi menutup tiket dari panel web dummy
//      (PATCH /tickets/{id}/close atau form dashboard) dengan
//      mencatat gangguan aktual + penyebab + tindakan (bahasa awam).
//      Pelanggan melihat ringkasannya di langkah 1 ("Riwayat
//      perbaikan sebelumnya") dan di layar Lacak Laporan ("Hasil
//      Perbaikan" + riwayat tiket lain nomor yang sama). Catatan
//      internal teknisi tidak pernah dikirim ke aplikasi.
//      Riwayat HANYA untuk ditampilkan — BUKAN fitur model
//      (aturan anti-sirkular Tahap 3).
//
// BATASAN JUJUR: aplikasi TIDAK membaca status jaringan live (tidak
// ada cek ODP/ONU real-time dan tidak ada nilai jaringan yang
// ditampilkan). "Penanganan jarak jauh" di sini adalah triase
// terpandu berdasarkan hasil klasifikasi + konfirmasi pelanggan,
// bukan pengecekan jaringan live. Panel Pemeriksaan Sistem memakai
// DATA DUMMY berlabel SIMULASI (nilai contoh deterministik dari
// nomor internet) karena akses ke sistem assurance asli dilarang
// perusahaan — akses asli butuh VPN GlobalProtect yang harus aktif
// terus, dan integrasi itu sengaja tidak dilakukan di capstone ini.
//
// Menjalankan:
//   1. Di laptop, jalankan API:  cd backend && ../.venv/bin/uvicorn app.main:app --port 8000
//   2. Teruskan port ke HP (USB debugging):  adb reverse tcp:8000 tcp:8000
//   3. flutter run -d <id-hp>
//   Jika HP dan laptop satu WiFi, ganti _apiBaseUrl dengan IP LAN laptop,
//   contoh: http://192.168.1.5:8000
//
// Dependensi tambahan:  flutter pub add http image_picker

import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';

void main() => runApp(const IndicareApp());

/// Alamat backend. 127.0.0.1 di HP hanya bekerja setelah `adb reverse`.
const String _apiBaseUrl = 'http://127.0.0.1:8000';

/// Warna identitas: merah IndiHome dan biru gelap, latar putih bersih.
const Color _indihomeRed = Color(0xFFE4002B);
const Color _navy = Color(0xFF12263A);
const Color _ink = Color(0xFF1A2027);
const Color _muted = Color(0xFF667085);
const Color _line = Color(0xFFE4E7EC);
const Color _surface = Color(0xFFF6F7F9);
const Color _green = Color(0xFF128C4A);

/// Area dominan per sektor, dari analisis alamat lookup
/// (docs/sektor-cideng.md). Ini pola yang paling banyak muncul,
/// BUKAN batas wilayah yang tegas — area yang sama bisa muncul di
/// sektor lain.
const Map<int, String> _sectorAreas = {
  1: 'Duri, Jembatan Lima, Sawah Lio',
  2: 'Tanah Sereal, Krukut, Glodok',
  3: 'Jembatan Besi, Kali Anyar, Angke',
};

class IndicareApp extends StatelessWidget {
  const IndicareApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'INDICARE',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        scaffoldBackgroundColor: Colors.white,
        colorScheme: const ColorScheme.light(
          primary: _indihomeRed,
          onPrimary: Colors.white,
          secondary: _navy,
          surface: Colors.white,
        ),
        appBarTheme: const AppBarTheme(
          backgroundColor: _navy,
          foregroundColor: Colors.white,
          elevation: 0,
          centerTitle: false,
        ),
        textTheme: const TextTheme(
          bodyMedium: TextStyle(color: _ink, fontSize: 15, height: 1.45),
          bodySmall: TextStyle(color: _muted, fontSize: 12.5),
        ),
      ),
      home: const ReportFlowScreen(),
    );
  }
}

/// Teknisi dari roster (tanpa NIK).
class TechnicianInfo {
  const TechnicianInfo({
    required this.nama,
    required this.sektor,
    required this.noTelp,
  });

  factory TechnicianInfo.fromJson(Map<String, dynamic> json) {
    return TechnicianInfo(
      nama: json['nama'] as String? ?? '',
      sektor: (json['sektor'] as num? ?? 0).toInt(),
      noTelp: json['no_telp'] as String? ?? '',
    );
  }

  final String nama;
  final int sektor;
  final String noTelp;
}

/// Paket internet pelanggan — DATA DUMMY (SIMULASI) dari API.
/// Master data tidak punya kolom paket/kecepatan, jadi paket
/// diturunkan deterministik dari nomor internet. Angka "maksimal
/// perangkat" adalah perkiraan praktis, bukan spesifikasi resmi.
class PaketInfo {
  const PaketInfo({
    required this.nama,
    required this.kecepatanMbps,
    required this.maksPerangkat,
    required this.cocokUntuk,
  });

  factory PaketInfo.fromJson(Map<String, dynamic> json) {
    return PaketInfo(
      nama: json['nama'] as String? ?? '-',
      kecepatanMbps: (json['kecepatan_mbps'] as num?)?.toInt() ?? 0,
      maksPerangkat: (json['maks_perangkat'] as num?)?.toInt() ?? 0,
      cocokUntuk: json['cocok_untuk'] as String? ?? '',
    );
  }

  final String nama;
  final int kecepatanMbps;
  final int maksPerangkat;
  final String cocokUntuk;

  /// Mis. "50 Mbps (SIMULASI)".
  String get label => '$nama (SIMULASI)';

  /// Mis. "Maks. ±8 perangkat".
  String get maksLabel => 'Maks. ±$maksPerangkat perangkat';
}

/// Hasil GET /customer/{service_no}.
class CustomerInfo {
  const CustomerInfo({
    required this.serviceNo,
    this.customerName,
    this.alamat,
    this.sektor,
    this.sektorNumber,
    this.namaTeknisi,
    this.teknisi,
    this.snOnt,
    this.paket,
  });

  factory CustomerInfo.fromJson(Map<String, dynamic> json) {
    final t = json['teknisi'] as Map<String, dynamic>?;
    final p = json['paket'] as Map<String, dynamic>?;
    return CustomerInfo(
      serviceNo: json['service_no'] as String? ?? '',
      customerName: json['customer_name'] as String?,
      alamat: json['alamat'] as String?,
      sektor: json['sektor'] as String?,
      sektorNumber: (json['sektor_number'] as num?)?.toInt(),
      namaTeknisi: json['nama_teknisi'] as String?,
      teknisi: t == null ? null : TechnicianInfo.fromJson(t),
      // SN ONT asli dari master data, bukan simulasi.
      snOnt: json['sn_ont'] as String?,
      // Paket internet — DATA DUMMY (SIMULASI).
      paket: p == null ? null : PaketInfo.fromJson(p),
    );
  }

  final String serviceNo;
  final String? customerName;
  final String? alamat;
  final String? sektor;
  final int? sektorNumber;
  final String? namaTeknisi;
  final TechnicianInfo? teknisi;
  final String? snOnt;
  final PaketInfo? paket;

  /// Label sektor + area dominannya, mis. "Sektor 1 — area Duri, ...".
  String get sectorLabel {
    if (sektorNumber == null) return sektor ?? 'Sektor belum tercatat';
    final area = _sectorAreas[sektorNumber!];
    if (area == null) return 'Sektor $sektorNumber';
    return 'Sektor $sektorNumber — area $area';
  }
}

/// Hasil GET /system-status/{service_no} — DATA DUMMY (SIMULASI),
/// bukan pengukuran jaringan nyata. Nilai diturunkan secara
/// deterministik dari nomor internet, jadi nomor yang sama selalu
/// mendapat nilai yang sama. Data yang sama tampil di halaman web
/// dummy GET /dummy-dashboard.
class SystemStatusInfo {
  const SystemStatusInfo({
    required this.statusJalur,
    this.odpTerdekat,
    this.redamanDbm,
    this.sinkronisasiMenitLalu,
    this.simulatedAt,
    required this.pelangganDitemukan,
    this.catatan,
    this.snOnt,
  });

  factory SystemStatusInfo.fromJson(Map<String, dynamic> json) {
    return SystemStatusInfo(
      statusJalur: json['status_jalur'] as String? ?? '-',
      odpTerdekat: json['odp_terdekat'] as String?,
      redamanDbm: (json['redaman_dbm'] as num?)?.toDouble(),
      sinkronisasiMenitLalu:
          (json['sinkronisasi_menit_lalu'] as num?)?.toInt(),
      simulatedAt: json['simulated_at'] as String?,
      pelangganDitemukan: json['pelanggan_ditemukan'] as bool? ?? false,
      catatan: json['catatan'] as String?,
      // SN ONT asli dari master data, BUKAN nilai simulasi.
      snOnt: json['sn_ont'] as String?,
    );
  }

  final String statusJalur;
  final String? odpTerdekat;
  final double? redamanDbm;
  final int? sinkronisasiMenitLalu;
  final String? simulatedAt;
  final bool pelangganDitemukan;
  final String? catatan;
  final String? snOnt;

  /// Redaman dengan koma desimal Indonesia, mis. "-20,1 dBm".
  String get redamanLabel => redamanDbm == null
      ? '-'
      : '${redamanDbm!.toStringAsFixed(1).replaceAll('.', ',')} dBm';

  /// Jam pemeriksaan (waktu lokal HP), mis. "12:14".
  String get simulatedAtLabel {
    if (simulatedAt == null) return '-';
    try {
      final dt = DateTime.parse(simulatedAt!).toLocal();
      final hh = dt.hour.toString().padLeft(2, '0');
      final mm = dt.minute.toString().padLeft(2, '0');
      return '$hh:$mm';
    } catch (_) {
      return simulatedAt!;
    }
  }
}

/// Satu pesan dalam percakapan. Pesan bot dapat membawa hasil klasifikasi.
class ChatMessage {
  ChatMessage.user(this.text) : fromUser = true, result = null;
  ChatMessage.bot(this.text, {this.result}) : fromUser = false;

  final String text;
  final bool fromUser;
  final ClassificationResult? result;
}

class ClassificationResult {
  const ClassificationResult({
    required this.predictedClass,
    required this.confidence,
    required this.needsFollowUp,
    required this.guidanceTitle,
    required this.guidanceSteps,
    required this.guidanceNote,
    required this.followUpQuestion,
    required this.pembuka,
    required this.probabilities,
  });

  factory ClassificationResult.fromJson(Map<String, dynamic> json) {
    final probs = (json['probabilities'] as Map<String, dynamic>? ?? {})
        .map((k, v) => MapEntry(k, (v as num).toDouble()));
    // Bentuk guidance dari API: {title, steps: [...], note} — bukan list.
    final guidance = json['guidance'] as Map<String, dynamic>? ?? {};
    return ClassificationResult(
      predictedClass: json['predicted_class'] as String? ?? 'LAINNYA',
      confidence: (json['confidence'] as num? ?? 0).toDouble(),
      needsFollowUp: json['needs_follow_up'] as bool? ?? false,
      guidanceTitle: guidance['title'] as String? ?? '',
      guidanceSteps: (guidance['steps'] as List<dynamic>? ?? [])
          .map((e) => e.toString())
          .toList(),
      guidanceNote: guidance['note'] as String? ?? '',
      followUpQuestion: json['follow_up_question'] as String?,
      // Kalimat pembuka dari API (baru). API lama tidak punya field ini
      // -> null, nanti pesan bot memakai kalimat lama sebagai fallback.
      pembuka: json['pembuka'] as String?,
      probabilities: probs,
    );
  }

  final String predictedClass;
  final double confidence;
  final bool needsFollowUp;
  final String guidanceTitle;
  final List<String> guidanceSteps;
  final String guidanceNote;
  final String? followUpQuestion;
  final String? pembuka;
  final Map<String, double> probabilities;
}

/// Nama dan warna tiap kelas gangguan, sesuai model Random Forest v1.
const Map<String, ({String label, Color color})> _classInfo = {
  'NO_INTERNET': (label: 'Tidak Ada Internet', color: Color(0xFFB42318)),
  'INTERNET_LAMBAT': (label: 'Internet Lambat', color: Color(0xFFB54708)),
  'KONEKSI_TIDAK_STABIL': (
    label: 'Koneksi Tidak Stabil',
    color: Color(0xFF6941C6),
  ),
  'GANGGUAN_PERANGKAT': (
    label: 'Gangguan Perangkat',
    color: Color(0xFF175CD3),
  ),
};

const List<String> _quickReplies = [
  'Internet mati total',
  'WiFi lemot',
  'Internet putus-putus',
  'Lampu LOS merah',
];

/// Status tiket, HARUS berurutan (sesuai backend):
/// DITERIMA -> DITUGASKAN -> DALAM_PERJALANAN -> TIBA_DI_LOKASI
/// -> SELESAI -> TERKONFIRMASI. TERKONFIRMASI adalah status final,
/// hanya lewat konfirmasi pelanggan setelah SELESAI.
const List<String> _ticketStatuses = [
  'DITERIMA',
  'DITUGASKAN',
  'DALAM_PERJALANAN',
  'TIBA_DI_LOKASI',
  'SELESAI',
  'TERKONFIRMASI',
];

const Map<String, String> _ticketStatusLabels = {
  'DITERIMA': 'Laporan Diterima',
  'DITUGASKAN': 'Teknisi Ditugaskan',
  'DALAM_PERJALANAN': 'Teknisi Dalam Perjalanan',
  'TIBA_DI_LOKASI': 'Teknisi Tiba di Lokasi',
  'SELESAI': 'Selesai',
  'TERKONFIRMASI': 'Terkonfirmasi Teratasi',
};

/// Satu entri riwayat status tiket.
class TicketStatusEntry {
  const TicketStatusEntry({required this.status, required this.waktu});

  factory TicketStatusEntry.fromJson(Map<String, dynamic> json) {
    return TicketStatusEntry(
      status: json['status'] as String? ?? '',
      waktu: json['waktu'] as String? ?? '',
    );
  }

  final String status;
  final String waktu;
}

/// Ringkasan penutupan tiket oleh teknisi — versi pelanggan.
///
/// Hanya berisi yang boleh dilihat pelanggan: gangguan aktual,
/// penyebab dan tindakan dalam bahasa awam, siapa yang menutup,
/// dan kapan. Catatan internal teknisi TIDAK pernah dikirim API
/// (dashboard web membacanya langsung dari store).
class TicketPenutupan {
  const TicketPenutupan({
    required this.gangguanAktual,
    required this.penyebab,
    required this.tindakan,
    this.ditutupOleh,
    required this.waktuSelesai,
  });

  factory TicketPenutupan.fromJson(Map<String, dynamic> json) {
    return TicketPenutupan(
      gangguanAktual: json['gangguan_aktual'] as String? ?? '',
      penyebab: json['penyebab'] as String? ?? '',
      tindakan: json['tindakan'] as String? ?? '',
      ditutupOleh: json['ditutup_oleh'] as String?,
      waktuSelesai: json['waktu_selesai'] as String? ?? '',
    );
  }

  final String gangguanAktual;
  final String penyebab;
  final String tindakan;
  final String? ditutupOleh;
  final String waktuSelesai;

  /// Label gangguan aktual, mis. "Tidak Ada Internet".
  String get gangguanLabel =>
      _classInfo[gangguanAktual]?.label ??
      (gangguanAktual == 'LAINNYA' ? 'Lainnya' : gangguanAktual);
}

/// Hasil POST/GET /tickets — satu tiket laporan beserta riwayatnya.
class TicketInfo {
  const TicketInfo({
    required this.ticketId,
    required this.serviceNo,
    this.customerName,
    required this.alamat,
    this.sektor,
    required this.kelas,
    this.confidence,
    this.teknisi,
    required this.status,
    required this.riwayat,
    required this.dibuatPada,
    this.penutupan,
  });

  factory TicketInfo.fromJson(Map<String, dynamic> json) {
    final tech = json['teknisi'] as Map<String, dynamic>?;
    final close = json['penutupan'] as Map<String, dynamic>?;
    return TicketInfo(
      ticketId: json['ticket_id'] as String? ?? '',
      serviceNo: json['service_no'] as String? ?? '',
      customerName: json['customer_name'] as String?,
      alamat: json['alamat'] as String? ?? '',
      sektor: (json['sektor'] as num?)?.toInt(),
      kelas: json['kelas'] as String? ?? '',
      confidence: (json['confidence'] as num?)?.toDouble(),
      teknisi: tech == null ? null : TechnicianInfo.fromJson(tech),
      status: json['status'] as String? ?? 'DITERIMA',
      riwayat: (json['riwayat'] as List<dynamic>? ?? [])
          .map((e) => TicketStatusEntry.fromJson(e as Map<String, dynamic>))
          .toList(),
      dibuatPada: json['dibuat_pada'] as String? ?? '',
      penutupan:
          close == null ? null : TicketPenutupan.fromJson(close),
    );
  }

  final String ticketId;
  final String serviceNo;
  final String? customerName;
  final String alamat;
  final int? sektor;
  final String kelas;
  final double? confidence;
  final TechnicianInfo? teknisi;
  final String status;
  final List<TicketStatusEntry> riwayat;
  final String dibuatPada;
  final TicketPenutupan? penutupan;

  /// Label kelas gangguan, mis. "Tidak Ada Internet".
  String get kelasLabel =>
      _classInfo[kelas]?.label ?? kelas;

  /// Waktu tercatat untuk satu status, atau null kalau belum dilewati.
  String? waktuUntuk(String status) {
    for (final entry in riwayat) {
      if (entry.status == status) return entry.waktu;
    }
    return null;
  }
}

/// Satu foto dokumentasi perangkat pada tiket (penggantian modem).
/// jenis "sn_lama" = SN ONT sebelum diganti, "sn_baru" = SN ONT
/// sesudah diganti. snTertulis adalah nomor SN yang diketik
/// pelanggan/teknisi secara opsional, supaya SN lama vs baru bisa
/// dibandingkan. url adalah path relatif file di server.
class TicketPhoto {
  const TicketPhoto({
    required this.jenis,
    required this.namaFile,
    this.snTertulis,
    required this.waktu,
    required this.url,
  });

  factory TicketPhoto.fromJson(Map<String, dynamic> json) {
    return TicketPhoto(
      jenis: json['jenis'] as String? ?? '',
      namaFile: json['nama_file'] as String? ?? '',
      snTertulis: json['sn_tertulis'] as String?,
      waktu: json['waktu'] as String? ?? '',
      url: json['url'] as String? ?? '',
    );
  }

  final String jenis;
  final String namaFile;
  final String? snTertulis;
  final String waktu;
  final String url;

  bool get isSnLama => jenis == 'sn_lama';
}

/// Format stempel waktu ISO ke "12 Des 2026, 14:30" (waktu lokal HP).
String formatWaktu(String iso) {
  try {
    final dt = DateTime.parse(iso).toLocal();
    const months = [
      'Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun',
      'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des',
    ];
    final hh = dt.hour.toString().padLeft(2, '0');
    final mm = dt.minute.toString().padLeft(2, '0');
    return '${dt.day} ${months[dt.month - 1]} ${dt.year}, $hh:$mm';
  } catch (_) {
    return iso;
  }
}

/// Hasil triase di langkah 4.
enum TriageOutcome { resolved, stillIssue }

class ReportFlowScreen extends StatefulWidget {
  const ReportFlowScreen({super.key});

  @override
  State<ReportFlowScreen> createState() => _ReportFlowScreenState();
}

class _ReportFlowScreenState extends State<ReportFlowScreen> {
  int _step = 1;

  // Langkah 1 — nomor internet.
  final TextEditingController _serviceNoController = TextEditingController();
  bool _checkingCustomer = false;
  String? _serviceNoError;
  String? _serviceNo;
  CustomerInfo? _customer;
  bool _customerNotFound = false;

  // Langkah 2 — chat keluhan.
  final List<ChatMessage> _messages = [
    ChatMessage.bot(
      'Silakan ceritakan gangguan internet yang Anda alami, misalnya '
      '"internet mati total" atau "WiFi lemot".',
    ),
  ];
  final TextEditingController _chatController = TextEditingController();
  final ScrollController _scrollController = ScrollController();
  bool _sending = false;
  ClassificationResult? _result;
  String? _complaint;

  // Langkah 3 — lokasi.
  final TextEditingController _addressController = TextEditingController();
  String? _addressError;

  // Langkah 4 — triase.
  TriageOutcome? _triage;
  SystemStatusInfo? _systemStatus;
  bool _checkingSystem = false;
  String? _systemError;

  // Tiket laporan (pelacakan progres).
  TicketInfo? _ticket;
  bool _creatingTicket = false;
  String? _ticketError;

  // Lacak laporan dari langkah 1.
  final TextEditingController _trackIdController = TextEditingController();
  bool _checkingTicket = false;
  String? _trackError;

  // Riwayat perbaikan nomor internet ini (tiket yang sudah ditutup
  // teknisi). Diambil lewat GET /tickets?service_no=... begitu
  // pelanggan ditemukan di langkah 1 — hanya yang punya penutupan.
  List<TicketInfo> _history = [];
  bool _loadingHistory = false;

  @override
  void dispose() {
    _serviceNoController.dispose();
    _chatController.dispose();
    _scrollController.dispose();
    _addressController.dispose();
    _trackIdController.dispose();
    super.dispose();
  }

  void _goToStep(int step) => setState(() => _step = step);

  void _reset() {
    setState(() {
      _step = 1;
      _serviceNoController.clear();
      _serviceNoError = null;
      _serviceNo = null;
      _customer = null;
      _customerNotFound = false;
      _messages
        ..clear()
        ..add(
          ChatMessage.bot(
            'Silakan ceritakan gangguan internet yang Anda alami, misalnya '
            '"internet mati total" atau "WiFi lemot".',
          ),
        );
      _chatController.clear();
      _result = null;
      _complaint = null;
      _addressController.clear();
      _addressError = null;
      _triage = null;
      _systemStatus = null;
      _systemError = null;
      _ticket = null;
      _ticketError = null;
      _trackIdController.clear();
      _trackError = null;
      _history = [];
      _loadingHistory = false;
    });
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOut,
        );
      }
    });
  }

  // ---------- Langkah 1: verifikasi nomor internet ----------

  Future<void> _checkCustomer() async {
    final raw = _serviceNoController.text.trim();
    final digits = raw.replaceAll(RegExp(r'[\s\-]'), '');
    if (!RegExp(r'^\d{12}$').hasMatch(digits)) {
      setState(() {
        _serviceNoError =
            'Masukkan nomor internet 12 digit, bukan nomor telepon. '
            'Contoh: 122510224324.';
      });
      return;
    }
    setState(() {
      _checkingCustomer = true;
      _serviceNoError = null;
      _customer = null;
      _customerNotFound = false;
      _history = [];
    });
    try {
      final response = await http
          .get(Uri.parse('$_apiBaseUrl/customer/$digits'))
          .timeout(const Duration(seconds: 15));
      if (response.statusCode == 200) {
        final customer = CustomerInfo.fromJson(
          jsonDecode(response.body) as Map<String, dynamic>,
        );
        setState(() {
          _customer = customer;
          _serviceNo = digits;
          _addressController.text = customer.alamat ?? '';
        });
        _loadHistory(digits);
      } else if (response.statusCode == 404) {
        setState(() {
          _customerNotFound = true;
          _serviceNo = digits;
          _addressController.text = '';
        });
        _loadHistory(digits);
      } else if (response.statusCode == 422) {
        setState(() {
          _serviceNoError =
              'Masukkan nomor internet 12 digit, bukan nomor telepon. '
              'Contoh: 122510224324.';
        });
      } else {
        setState(() {
          _serviceNoError = 'Server menjawab ${response.statusCode}. Coba lagi.';
        });
      }
    } catch (_) {
      setState(() {
        _serviceNoError =
            'Tidak dapat terhubung ke server. Pastikan API INDICARE sudah '
            'berjalan di laptop dan perintah "adb reverse tcp:8000 tcp:8000" '
            'sudah dijalankan, lalu coba lagi.';
      });
    } finally {
      setState(() => _checkingCustomer = false);
    }
  }

  /// Riwayat perbaikan nomor internet ini (langkah 1).
  ///
  /// GET /tickets?service_no=... mengembalikan semua tiket nomor itu;
  /// yang ditampilkan hanya yang sudah ditutup teknisi (punya
  /// `penutupan`), urut terbaru dulu. Kalau gagal (mis. server
  /// sibuk), riwayat diam-diam kosong — bukan error yang menghalangi
  /// pelanggan lanjut, karena riwayat hanya info tambahan.
  Future<void> _loadHistory(String serviceNo) async {
    setState(() => _loadingHistory = true);
    try {
      final response = await http
          .get(Uri.parse('$_apiBaseUrl/tickets?service_no=$serviceNo'))
          .timeout(const Duration(seconds: 15));
      if (!mounted) return;
      if (response.statusCode == 200) {
        final items = (jsonDecode(response.body) as List<dynamic>)
            .map((e) => TicketInfo.fromJson(e as Map<String, dynamic>))
            .where((t) => t.penutupan != null)
            .toList();
        setState(() => _history = items);
      }
    } catch (_) {
      // Riwayat gagal dimuat: biarkan kosong, jangan halangi pelanggan.
    } finally {
      if (mounted) setState(() => _loadingHistory = false);
    }
  }

  // ---------- Langkah 2: chat klasifikasi ----------

  Future<void> _send(String rawText) async {
    final text = rawText.trim();
    if (text.isEmpty || _sending) return;
    _chatController.clear();
    setState(() {
      _messages.add(ChatMessage.user(text));
      _sending = true;
    });
    _scrollToBottom();

    try {
      final response = await http
          .post(
            Uri.parse('$_apiBaseUrl/predict'),
            headers: {'Content-Type': 'application/json'},
            // Kirim nomor internet kalau ada — supaya bot bisa
            // menjelaskan paket pelanggan (dummy) di panduannya.
            body: jsonEncode({
              'summary': text,
              if (_serviceNo != null) 'service_no': _serviceNo,
            }),
          )
          .timeout(const Duration(seconds: 15));

      if (response.statusCode != 200) {
        throw Exception('Server menjawab ${response.statusCode}');
      }
      final result = ClassificationResult.fromJson(
        jsonDecode(response.body) as Map<String, dynamic>,
      );
      final info = _classInfo[result.predictedClass];
      final label = (info?.label ?? result.predictedClass).toLowerCase();
      final pct = (result.confidence * 100).toStringAsFixed(0);
      final reply = StringBuffer();
      final pembuka = result.pembuka;
      if (pembuka != null && pembuka.isNotEmpty) {
        // Kalimat pembuka dari API (bervariasi per keluhan), disusul
        // info kelas + keyakinan dengan bahasa yang menyesuaikan
        // tingkat keyakinan — bukan kalimat kaku yang sama tiap kali.
        reply.write('$pembuka ');
        if (result.confidence >= 0.7) {
          reply.write(
            'Dari yang diceritakan tadi, yang paling mengarah itu $label — '
            'keyakinan saya sekitar $pct%. ',
          );
        } else if (result.confidence >= 0.5) {
          reply.write(
            'Dari ceritanya, kemungkinan besar ini $label, dengan '
            'keyakinan sekitar $pct%. ',
          );
        } else {
          reply.write(
            'Sejauh ini yang paling mendekati itu $label, tapi '
            'keyakinannya baru sekitar $pct% — jadi masih perlu '
            'dipastikan lagi. ',
          );
        }
        reply.write('Ini masih klasifikasi awal ya, bukan diagnosis final.');
      } else {
        // API lama tanpa field pembuka — pakai kalimat lama.
        reply.write(
          'Berdasarkan keluhan Anda, gangguan terindikasi sebagai $label '
          '(keyakinan $pct%). Ini adalah klasifikasi awal, bukan '
          'diagnosis final.',
        );
      }
      if (result.needsFollowUp && result.followUpQuestion != null) {
        reply.write(' ${result.followUpQuestion}');
      }
      setState(() {
        _messages.add(ChatMessage.bot(reply.toString(), result: result));
        _result = result;
        _complaint = text;
      });
    } catch (_) {
      setState(() {
        _messages.add(
          ChatMessage.bot(
            'Maaf, saya tidak dapat terhubung ke server klasifikasi. '
            'Pastikan API INDICARE sudah berjalan di laptop dan perintah '
            '"adb reverse tcp:8000 tcp:8000" sudah dijalankan, lalu coba lagi.',
          ),
        );
      });
    } finally {
      setState(() => _sending = false);
      _scrollToBottom();
    }
  }

  // ---------- Langkah 4: status sistem (SIMULASI) ----------

  /// Ambil status sistem dari endpoint dummy GET /system-status.
  /// Panel ini membaca data dari "sistem" (web dummy), bukan nilai
  /// hardcode di aplikasi. Gagal dimuat tidak menghentikan alur —
  /// triase tetap bisa lanjut.
  Future<void> _fetchSystemStatus() async {
    final no = _serviceNo;
    if (no == null) return;
    setState(() {
      _checkingSystem = true;
      _systemError = null;
    });
    try {
      final response = await http
          .get(Uri.parse('$_apiBaseUrl/system-status/$no'))
          .timeout(const Duration(seconds: 15));
      if (response.statusCode == 200) {
        setState(() {
          _systemStatus = SystemStatusInfo.fromJson(
            jsonDecode(response.body) as Map<String, dynamic>,
          );
        });
      } else {
        setState(() {
          _systemError = 'Pemeriksaan sistem tidak dapat dimuat.';
        });
      }
    } catch (_) {
      setState(() {
        _systemError = 'Pemeriksaan sistem tidak dapat dimuat.';
      });
    } finally {
      setState(() => _checkingSystem = false);
    }
  }

  // ---------- Tiket laporan (pelacakan progres) ----------

  /// Buat tiket dari laporan yang sudah melewati triase (POST /tickets).
  /// Dipanggil setelah teknisi ditampilkan di langkah 4.
  Future<void> _createTicket() async {
    final result = _result;
    final no = _serviceNo;
    if (result == null || no == null || _creatingTicket) return;
    final tech = _customer?.teknisi;
    setState(() {
      _creatingTicket = true;
      _ticketError = null;
    });
    try {
      final response = await http
          .post(
            Uri.parse('$_apiBaseUrl/tickets'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({
              'service_no': no,
              'customer_name': _customer?.customerName,
              'alamat': _addressController.text.trim(),
              'kelas': result.predictedClass,
              'confidence': result.confidence,
              'teknisi_nama': tech?.nama,
              'teknisi_no_telp': tech?.noTelp,
              'sektor_number': _customer?.sektorNumber,
            }),
          )
          .timeout(const Duration(seconds: 15));
      if (response.statusCode == 201) {
        setState(() {
          _ticket = TicketInfo.fromJson(
            jsonDecode(response.body) as Map<String, dynamic>,
          );
        });
      } else {
        setState(() {
          _ticketError =
              'Laporan tidak dapat dibuat (server menjawab '
              '${response.statusCode}). Coba lagi.';
        });
      }
    } catch (_) {
      setState(() {
        _ticketError =
            'Tidak dapat terhubung ke server. Pastikan API INDICARE sudah '
            'berjalan di laptop dan perintah "adb reverse tcp:8000 tcp:8000" '
            'sudah dijalankan, lalu coba lagi.';
      });
    } finally {
      setState(() => _creatingTicket = false);
    }
  }

  /// Buka layar Lacak Laporan untuk satu tiket.
  /// snOntAwal (opsional) adalah SN ONT dari data master yang sudah
  /// diketahui dari langkah 1 — dipakai sebagai referensi di seksi
  /// foto ("SN ONT tercatat di data"). Dari pencarian nomor tiket,
  /// nilainya null (tidak diketahui).
  void _openTrackTicket(TicketInfo ticket, {String? snOntAwal}) {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => TrackTicketScreen(
          ticket: ticket,
          snOntAwal: snOntAwal,
        ),
      ),
    );
  }

  /// Lacak laporan dari langkah 1: cari berdasarkan nomor tiket.
  Future<void> _lookupTicket() async {
    final raw = _trackIdController.text.trim().toUpperCase();
    if (raw.isEmpty) {
      setState(() => _trackError = 'Masukkan nomor tiket, mis. IND-20261210-0001.');
      return;
    }
    setState(() {
      _checkingTicket = true;
      _trackError = null;
    });
    try {
      final response = await http
          .get(Uri.parse('$_apiBaseUrl/tickets/$raw'))
          .timeout(const Duration(seconds: 15));
      if (response.statusCode == 200) {
        final ticket = TicketInfo.fromJson(
          jsonDecode(response.body) as Map<String, dynamic>,
        );
        _openTrackTicket(ticket);
      } else if (response.statusCode == 404) {
        setState(() {
          _trackError =
              'Laporan tidak ditemukan. Periksa kembali nomor tiket Anda.';
        });
      } else {
        setState(() {
          _trackError = 'Server menjawab ${response.statusCode}. Coba lagi.';
        });
      }
    } catch (_) {
      setState(() {
        _trackError =
            'Tidak dapat terhubung ke server. Pastikan API INDICARE sudah '
            'berjalan di laptop dan perintah "adb reverse tcp:8000 tcp:8000" '
            'sudah dijalankan, lalu coba lagi.';
      });
    } finally {
      setState(() => _checkingTicket = false);
    }
  }

  // ---------- Langkah 4: triase ----------

  String get _resultLabel {
    if (_result == null) return 'Belum terklasifikasi';
    return _classInfo[_result!.predictedClass]?.label ??
        _result!.predictedClass;
  }

  /// Kelas yang biasanya tetap butuh kunjungan teknisi walau sudah
  /// restart: tidak ada internet total, atau lampu LOS merah.
  bool get _likelyNeedsVisit {
    if (_result == null) return false;
    if (_result!.predictedClass == 'NO_INTERNET') return true;
    if (_result!.predictedClass == 'GANGGUAN_PERANGKAT' &&
        (_complaint ?? '').toLowerCase().contains('los')) {
      return true;
    }
    return false;
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(9),
              child: Image.asset(
                'assets/logo_indicare.png',
                width: 38,
                height: 38,
                fit: BoxFit.cover,
              ),
            ),
            const SizedBox(width: 12),
            const Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'INDICARE',
                    style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
                  ),
                  Row(
                    children: [
                      Icon(Icons.circle, size: 8, color: Color(0xFF32D583)),
                      SizedBox(width: 5),
                      Text(
                        'Layanan gangguan IndiHome — Cideng',
                        style: TextStyle(fontSize: 12, color: Colors.white70),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
      body: Column(
        children: [
          _StepIndicator(step: _step),
          Expanded(child: _buildStep()),
        ],
      ),
    );
  }

  Widget _buildStep() {
    switch (_step) {
      case 1:
        return _buildServiceNoStep();
      case 2:
        return _buildChatStep();
      case 3:
        return _buildAddressStep();
      case 4:
      default:
        return _buildTriageStep();
    }
  }

  // ---------- Tampilan langkah 1 ----------

  Widget _buildServiceNoStep() {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Nomor Internet',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 6),
          const Text(
            'Masukkan nomor internet Anda (12 digit) untuk memverifikasi '
            'data pelanggan Cideng. Layanan ini hanya untuk area Cideng.',
            style: TextStyle(color: _muted, height: 1.5),
          ),
          const SizedBox(height: 20),
          TextField(
            controller: _serviceNoController,
            keyboardType: TextInputType.number,
            maxLength: 12,
            enabled: !_checkingCustomer,
            textInputAction: TextInputAction.search,
            onSubmitted: (_) => _checkCustomer(),
            decoration: InputDecoration(
              labelText: 'Nomor internet',
              hintText: 'Contoh: 122510224324',
              counterText: '',
              errorText: _serviceNoError,
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(10),
              ),
            ),
          ),
          const SizedBox(height: 14),
          SizedBox(
            width: double.infinity,
            child: FilledButton(
              onPressed: _checkingCustomer ? null : _checkCustomer,
              style: FilledButton.styleFrom(
                backgroundColor: _indihomeRed,
                padding: const EdgeInsets.symmetric(vertical: 14),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(10),
                ),
              ),
              child: _checkingCustomer
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(
                        strokeWidth: 2.5,
                        color: Colors.white,
                      ),
                    )
                  : const Text(
                      'Cari Pelanggan',
                      style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                    ),
            ),
          ),
          if (_customer != null) ...[
            const SizedBox(height: 20),
            _CustomerCard(customer: _customer!),
            if (_loadingHistory) ...[
              const SizedBox(height: 16),
              const Row(
                children: [
                  SizedBox(
                    width: 16,
                    height: 16,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  ),
                  SizedBox(width: 8),
                  Text(
                    'Memuat riwayat perbaikan...',
                    style: TextStyle(color: _muted),
                  ),
                ],
              ),
            ] else if (_history.isNotEmpty) ...[
              const SizedBox(height: 16),
              _HistoryCard(history: _history),
            ],
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: () => _goToStep(2),
                style: FilledButton.styleFrom(
                  backgroundColor: _navy,
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(10),
                  ),
                ),
                child: const Text(
                  'Lanjut ke Keluhan',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                ),
              ),
            ),
          ],
          if (_customerNotFound) ...[
            const SizedBox(height: 20),
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: _surface,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: _line),
              ),
              child: const Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Nomor tidak ditemukan di data Cideng',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                  SizedBox(height: 6),
                  Text(
                    'Periksa kembali 12 digit nomor internet Anda. Bisa '
                    'jadi Anda pelanggan baru (data kami sampai 8 Oktober '
                    '2026) atau salah ketik. Anda tetap bisa lanjut — '
                    'alamat akan diminta diketik manual di langkah '
                    'berikutnya.',
                    style: TextStyle(color: _muted, height: 1.5),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton(
                onPressed: () => _goToStep(2),
                style: OutlinedButton.styleFrom(
                  side: const BorderSide(color: _navy),
                  foregroundColor: _navy,
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(10),
                  ),
                ),
                child: const Text(
                  'Lanjut dengan Alamat Manual',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                ),
              ),
            ),
          ],
          const Divider(height: 40),
          const Text(
            'Lacak Laporan',
            style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 6),
          const Text(
            'Sudah pernah buat laporan? Masukkan nomor tiket untuk '
            'melihat progresnya — teknisi sudah jalan atau belum.',
            style: TextStyle(color: _muted, height: 1.5),
          ),
          const SizedBox(height: 14),
          TextField(
            controller: _trackIdController,
            textCapitalization: TextCapitalization.characters,
            enabled: !_checkingTicket,
            textInputAction: TextInputAction.search,
            onSubmitted: (_) => _lookupTicket(),
            decoration: InputDecoration(
              labelText: 'Nomor tiket',
              hintText: 'Contoh: IND-20261210-0001',
              errorText: _trackError,
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(10),
              ),
            ),
          ),
          const SizedBox(height: 14),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton(
              onPressed: _checkingTicket ? null : _lookupTicket,
              style: OutlinedButton.styleFrom(
                side: const BorderSide(color: _indihomeRed),
                foregroundColor: _indihomeRed,
                padding: const EdgeInsets.symmetric(vertical: 14),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(10),
                ),
              ),
              child: _checkingTicket
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(strokeWidth: 2.5),
                    )
                  : const Text(
                      'Lacak Laporan',
                      style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                    ),
            ),
          ),
        ],
      ),
    );
  }

  // ---------- Tampilan langkah 2 ----------

  Widget _buildChatStep() {
    return Column(
      children: [
        Align(
          alignment: Alignment.centerLeft,
          child: TextButton(
            onPressed: () => _goToStep(1),
            child: const Text(
              '← Ubah nomor internet',
              style: TextStyle(color: _muted),
            ),
          ),
        ),
        Expanded(
          child: Container(
            color: _surface,
            child: ListView.builder(
              controller: _scrollController,
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
              itemCount: _messages.length + (_sending ? 1 : 0),
              itemBuilder: (context, index) {
                if (index == _messages.length) {
                  return const _TypingBubble();
                }
                return _MessageBubble(message: _messages[index]);
              },
            ),
          ),
        ),
        if (_result != null)
          Container(
            color: Colors.white,
            padding: const EdgeInsets.fromLTRB(16, 10, 16, 4),
            child: SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: () => _goToStep(3),
                style: FilledButton.styleFrom(
                  backgroundColor: _navy,
                  padding: const EdgeInsets.symmetric(vertical: 13),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(10),
                  ),
                ),
                child: const Text(
                  'Lanjut ke Konfirmasi Lokasi',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                ),
              ),
            ),
          ),
        _QuickReplies(
          enabled: !_sending,
          onSelected: _send,
        ),
        _Composer(
          controller: _chatController,
          sending: _sending,
          onSend: () => _send(_chatController.text),
        ),
      ],
    );
  }

  // ---------- Tampilan langkah 3 ----------

  Widget _buildAddressStep() {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Konfirmasi Lokasi',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 6),
          Text(
            _customer?.alamat != null
                ? 'Alamat di bawah ini dari data pelanggan. Periksa dan '
                    'ubah bila lokasi perbaikannya berbeda.'
                : 'Alamat Anda tidak ada di data kami. Tulis alamat lengkap '
                    'lokasi perbaikan.',
            style: const TextStyle(color: _muted, height: 1.5),
          ),
          const SizedBox(height: 20),
          TextField(
            controller: _addressController,
            maxLines: 4,
            textInputAction: TextInputAction.done,
            decoration: InputDecoration(
              labelText: 'Alamat lokasi perbaikan',
              hintText: 'Nama jalan, nomor rumah, RT/RW, kelurahan',
              errorText: _addressError,
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(10),
              ),
            ),
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: () => _goToStep(2),
                  style: OutlinedButton.styleFrom(
                    side: const BorderSide(color: _navy),
                    foregroundColor: _navy,
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                  child: const Text('Kembali'),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                flex: 2,
                child: FilledButton(
                  onPressed: () {
                    if (_addressController.text.trim().isEmpty) {
                      setState(() {
                        _addressError = 'Alamat lokasi perbaikan wajib diisi.';
                      });
                      return;
                    }
                    setState(() => _addressError = null);
                    _fetchSystemStatus();
                    _goToStep(4);
                  },
                  style: FilledButton.styleFrom(
                    backgroundColor: _indihomeRed,
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                  child: const Text(
                    'Lanjut ke Penanganan',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  // ---------- Tampilan langkah 4 ----------

  Widget _buildTriageStep() {
    final result = _result;
    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Penanganan',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 16),
          _SummaryCard(
            serviceNo: _serviceNo,
            customerName: _customer?.customerName,
            address: _addressController.text.trim(),
            resultLabel: _resultLabel,
            confidence: result?.confidence,
          ),
          const SizedBox(height: 16),
          if (_checkingSystem)
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: _line),
              ),
              child: const Row(
                children: [
                  SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2.5),
                  ),
                  SizedBox(width: 12),
                  Text('Memeriksa sistem...'),
                ],
              ),
            )
          else if (_systemStatus != null)
            _SystemStatusPanel(status: _systemStatus!)
          else if (_systemError != null)
            Text(
              _systemError!,
              style: const TextStyle(color: _muted),
            ),
          if (_systemStatus != null || _systemError != null)
            const SizedBox(height: 16),
          if (_triage == null) ...[
            _TriagePanel(
              result: result,
              likelyNeedsVisit: _likelyNeedsVisit,
              onResolved: () => setState(() => _triage = TriageOutcome.resolved),
              onStillIssue: () => setState(() => _triage = TriageOutcome.stillIssue),
            ),
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: TextButton(
                onPressed: () => _goToStep(3),
                child: const Text(
                  '← Kembali ke Konfirmasi Lokasi',
                  style: TextStyle(color: _muted),
                ),
              ),
            ),
          ],
          if (_triage == TriageOutcome.resolved) ...[
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: const Color(0xFFECFDF3),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: const Color(0xFFABEFC6)),
              ),
              child: const Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(Icons.check_circle, color: _green, size: 22),
                      SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'Laporan selesai — gangguan teratasi tanpa '
                          'kunjungan teknisi',
                          style: TextStyle(
                            fontWeight: FontWeight.w700,
                            fontSize: 15,
                            height: 1.4,
                          ),
                        ),
                      ),
                    ],
                  ),
                  SizedBox(height: 8),
                  Text(
                    'Terima kasih sudah mencoba penanganan jarak jauh. '
                    'Kalau gangguan muncul lagi, silakan buat laporan baru.',
                    style: TextStyle(color: _muted, height: 1.5),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),
            _ResetButton(onPressed: _reset),
          ],
          if (_triage == TriageOutcome.stillIssue) ...[
            _TechnicianCard(
              technician: _customer?.teknisi,
            ),
            const SizedBox(height: 16),
            if (_ticket == null) ...[
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: _creatingTicket ? null : _createTicket,
                  style: FilledButton.styleFrom(
                    backgroundColor: _indihomeRed,
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                  child: _creatingTicket
                      ? const SizedBox(
                          width: 20,
                          height: 20,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            color: Colors.white,
                          ),
                        )
                      : const Text(
                          'Buat Laporan & Lacak',
                          style: TextStyle(
                            fontSize: 15,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                ),
              ),
              const SizedBox(height: 8),
              const Text(
                'Laporan Anda diberi nomor tiket supaya progresnya bisa '
                'dilacak — teknisi sudah jalan, sudah tiba, atau sudah '
                'selesai.',
                style: TextStyle(color: _muted, height: 1.5),
              ),
              if (_ticketError != null) ...[
                const SizedBox(height: 8),
                Text(
                  _ticketError!,
                  style: const TextStyle(color: _indihomeRed, height: 1.5),
                ),
              ],
            ] else ...[
              _TicketMiniCard(ticket: _ticket!),
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: () => _openTrackTicket(
                    _ticket!,
                    snOntAwal: _customer?.snOnt,
                  ),
                  style: FilledButton.styleFrom(
                    backgroundColor: _navy,
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                  child: const Text(
                    'Lihat Progres Laporan',
                    style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                  ),
                ),
              ),
            ],
            const SizedBox(height: 16),
            _ResetButton(onPressed: _reset),
          ],
        ],
      ),
    );
  }
}

/// Indikator 4 langkah di atas layar.
class _StepIndicator extends StatelessWidget {
  const _StepIndicator({required this.step});

  final int step;

  static const _labels = ['Nomor', 'Keluhan', 'Lokasi', 'Penanganan'];

  @override
  Widget build(BuildContext context) {
    return Container(
      color: Colors.white,
      padding: const EdgeInsets.fromLTRB(20, 14, 20, 12),
      child: Row(
        children: List.generate(4, (index) {
          final number = index + 1;
          final isDone = number < step;
          final isCurrent = number == step;
          final color = isDone
              ? _indihomeRed
              : isCurrent
                  ? _navy
                  : _line;
          final circle = Container(
            width: 28,
            height: 28,
            decoration: BoxDecoration(
              color: isDone || isCurrent ? color : Colors.white,
              shape: BoxShape.circle,
              border: Border.all(color: color, width: 1.5),
            ),
            alignment: Alignment.center,
            child: isDone
                ? const Icon(Icons.check, size: 15, color: Colors.white)
                : Text(
                    '$number',
                    style: TextStyle(
                      color: isCurrent ? Colors.white : _muted,
                      fontWeight: FontWeight.w700,
                      fontSize: 13,
                    ),
                  ),
          );
          final label = Text(
            _labels[index],
            style: TextStyle(
              fontSize: 11,
              fontWeight: isCurrent ? FontWeight.w700 : FontWeight.w400,
              color: isCurrent ? _ink : _muted,
            ),
          );
          return Expanded(
            child: Column(
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Container(
                        height: 1.5,
                        color: index == 0
                            ? Colors.transparent
                            : (number <= step ? _indihomeRed : _line),
                      ),
                    ),
                    circle,
                    Expanded(
                      child: Container(
                        height: 1.5,
                        color: index == 3
                            ? Colors.transparent
                            : (number < step ? _indihomeRed : _line),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 5),
                label,
              ],
            ),
          );
        }),
      ),
    );
  }
}

/// Kartu data pelanggan dari lookup (langkah 1).
class _CustomerCard extends StatelessWidget {
  const _CustomerCard({required this.customer});

  final CustomerInfo customer;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: _line),
        boxShadow: const [
          BoxShadow(
            color: Color(0x0A101828),
            blurRadius: 8,
            offset: Offset(0, 2),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.person_outline, size: 18, color: _navy),
              SizedBox(width: 8),
              Text(
                'DATA PELANGGAN DITEMUKAN',
                style: TextStyle(
                  color: _muted,
                  fontWeight: FontWeight.w700,
                  fontSize: 11,
                  letterSpacing: 0.6,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          _CustomerRow(
            label: 'Nomor internet',
            value: customer.serviceNo,
          ),
          _CustomerRow(
            label: 'Nama',
            value: customer.customerName ?? 'Tidak tercatat',
          ),
          _CustomerRow(
            label: 'Alamat',
            value: customer.alamat ?? 'Tidak tercatat',
          ),
          _CustomerRow(
            label: 'Sektor',
            value: customer.sectorLabel,
          ),
          if (customer.paket != null) ...[
            _CustomerRow(
              label: 'Paket internet',
              value: customer.paket!.label,
            ),
            _CustomerRow(
              label: 'Maks. perangkat',
              value: customer.paket!.maksLabel,
            ),
          ],
        ],
      ),
    );
  }
}

/// Kartu riwayat perbaikan sebelumnya (langkah 1).
///
/// Muncul setelah pelanggan ditemukan: daftar tiket nomor ini yang
/// sudah ditutup teknisi — tanggal selesai, gangguan aktual, penyebab
/// dan tindakan dalam bahasa awam. Kalau belum pernah ada perbaikan,
/// kartu tidak muncul sama sekali.
class _HistoryCard extends StatelessWidget {
  const _HistoryCard({required this.history});

  final List<TicketInfo> history;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: _surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: _line),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Riwayat perbaikan sebelumnya (${history.length})',
            style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 4),
          const Text(
            'Perbaikan nomor internet ini yang sudah selesai sebelumnya.',
            style: TextStyle(color: _muted, height: 1.5),
          ),
          const SizedBox(height: 12),
          for (final ticket in history) ...[
            _HistoryEntry(ticket: ticket),
            if (ticket != history.last) const Divider(height: 20),
          ],
        ],
      ),
    );
  }
}

/// Satu entri riwayat: tanggal selesai + gangguan + penyebab + tindakan.
class _HistoryEntry extends StatelessWidget {
  const _HistoryEntry({required this.ticket});

  final TicketInfo ticket;

  @override
  Widget build(BuildContext context) {
    final close = ticket.penutupan!;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          formatWaktu(close.waktuSelesai),
          style: const TextStyle(
            color: _muted,
            fontWeight: FontWeight.w700,
            fontSize: 12,
          ),
        ),
        const SizedBox(height: 4),
        Text(
          close.gangguanLabel,
          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
        ),
        const SizedBox(height: 2),
        Text(close.penyebab, style: const TextStyle(height: 1.5)),
        Text(
          'Tindakan: ${close.tindakan}',
          style: const TextStyle(height: 1.5),
        ),
      ],
    );
  }
}

class _CustomerRow extends StatelessWidget {
  const _CustomerRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 110,
            child: Text(label, style: const TextStyle(color: _muted)),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(fontWeight: FontWeight.w600, height: 1.4),
            ),
          ),
        ],
      ),
    );
  }
}

/// Ringkasan laporan (langkah 4).
class _SummaryCard extends StatelessWidget {
  const _SummaryCard({
    required this.serviceNo,
    required this.customerName,
    required this.address,
    required this.resultLabel,
    required this.confidence,
  });

  final String? serviceNo;
  final String? customerName;
  final String address;
  final String resultLabel;
  final double? confidence;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: _surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: _line),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'RINGKASAN LAPORAN',
            style: TextStyle(
              color: _muted,
              fontWeight: FontWeight.w700,
              fontSize: 11,
              letterSpacing: 0.6,
            ),
          ),
          const SizedBox(height: 12),
          _CustomerRow(
            label: 'Nomor internet',
            value: serviceNo ?? '-',
          ),
          _CustomerRow(
            label: 'Nama',
            value: customerName ?? 'Tidak tercatat',
          ),
          _CustomerRow(label: 'Alamat', value: address),
          _CustomerRow(
            label: 'Gangguan',
            value: confidence == null
                ? resultLabel
                : '$resultLabel (${(confidence! * 100).toStringAsFixed(0)}%)',
          ),
        ],
      ),
    );
  }
}

/// Panel Pemeriksaan Sistem — DATA DUMMY berlabel SIMULASI.
///
/// Panel ini membaca data dari endpoint GET /system-status (sumber
/// datanya sama dengan yang tampil di halaman web dummy
/// GET /dummy-dashboard), bukan nilai hardcode di aplikasi.
/// Bukan pengukuran jaringan nyata: nilai diturunkan secara
/// deterministik dari nomor internet. Label SIMULASI harus selalu
/// terlihat, dan catatan di bawah menjelaskan batasannya.
class _SystemStatusPanel extends StatelessWidget {
  const _SystemStatusPanel({required this.status});

  final SystemStatusInfo status;

  @override
  Widget build(BuildContext context) {
    final isNormal = status.statusJalur.toLowerCase() == 'normal';
    final statusColor = isNormal ? _green : _indihomeRed;
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: _line),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.monitor_heart_outlined, size: 18, color: _navy),
              const SizedBox(width: 8),
              const Expanded(
                child: Text(
                  'Pemeriksaan Sistem',
                  style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(
                  color: _indihomeRed,
                  borderRadius: BorderRadius.circular(20),
                ),
                child: const Text(
                  'SIMULASI',
                  style: TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.w700,
                    fontSize: 11,
                    letterSpacing: 0.6,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          _CustomerRow(
            label: 'Status jalur',
            value: status.statusJalur,
          ),
          _CustomerRow(
            label: 'ODP terdekat',
            // Master data tidak punya kolom ODP — jangan dikarang.
            value: status.odpTerdekat ?? 'Tidak tercatat di data',
          ),
          _CustomerRow(
            label: 'SN ONT',
            // SN ONT adalah data ASLI dari master data, bukan simulasi.
            value: status.snOnt ?? 'Tidak tercatat di data',
          ),
          _CustomerRow(
            label: 'Redaman',
            value: status.redamanLabel,
          ),
          _CustomerRow(
            label: 'Sinkronisasi terakhir',
            value: status.sinkronisasiMenitLalu == null
                ? '-'
                : '${status.sinkronisasiMenitLalu} menit lalu',
          ),
          _CustomerRow(
            label: 'Diperiksa pada',
            value: status.simulatedAtLabel,
          ),
          const SizedBox(height: 4),
          const Text(
            'SN ONT di atas berasal dari data master (bukan simulasi). '
            'ODP tidak tercatat di data master, jadi tidak ditampilkan.',
            style: TextStyle(
              color: _muted,
              fontSize: 12,
              fontStyle: FontStyle.italic,
              height: 1.5,
            ),
          ),
          const SizedBox(height: 4),
          Row(
            children: [
              Icon(Icons.circle, size: 8, color: statusColor),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  isNormal
                      ? 'Jalur tercatat normal (simulasi).'
                      : 'Jalur tercatat terganggu (simulasi) — coba langkah '
                          'penanganan di bawah ini.',
                  style: const TextStyle(color: _muted, height: 1.5),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Text(
            status.catatan ??
                'SIMULASI — data contoh untuk demo, bukan pengukuran '
                    'jaringan nyata.',
            style: const TextStyle(
              color: _muted,
              fontSize: 12,
              fontStyle: FontStyle.italic,
              height: 1.5,
            ),
          ),
        ],
      ),
    );
  }
}

/// Panel triase: panduan jarak jauh + pertanyaan konfirmasi.
class _TriagePanel extends StatelessWidget {
  const _TriagePanel({
    required this.result,
    required this.likelyNeedsVisit,
    required this.onResolved,
    required this.onStillIssue,
  });

  final ClassificationResult? result;
  final bool likelyNeedsVisit;
  final VoidCallback onResolved;
  final VoidCallback onStillIssue;

  @override
  Widget build(BuildContext context) {
    final steps = result?.guidanceSteps ?? const <String>[];
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: _line),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.build_outlined, size: 18, color: _navy),
              SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Penanganan Jarak Jauh',
                  style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          const Text(
            'Tidak semua gangguan butuh teknisi datang. Coba dulu '
            'langkah-langkah di bawah ini.',
            style: TextStyle(color: _muted, height: 1.5),
          ),
          if (steps.isNotEmpty) ...[
            const SizedBox(height: 12),
            ...steps.asMap().entries.map(
                  (e) => Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Container(
                          width: 22,
                          height: 22,
                          decoration: BoxDecoration(
                            color: _surface,
                            borderRadius: BorderRadius.circular(11),
                            border: Border.all(color: _line),
                          ),
                          alignment: Alignment.center,
                          child: Text(
                            '${e.key + 1}',
                            style: const TextStyle(
                              fontWeight: FontWeight.w700,
                              fontSize: 12,
                            ),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Text(e.value, style: const TextStyle(height: 1.45)),
                        ),
                      ],
                    ),
                  ),
                ),
          ],
          const SizedBox(height: 6),
          const Text(
            'Catatan: aplikasi ini tidak membaca status jaringan secara '
            'langsung — langkah di atas adalah panduan berdasarkan hasil '
            'klasifikasi keluhan Anda, bukan hasil pengecekan jaringan live.',
            style: TextStyle(
              color: _muted,
              fontSize: 12,
              fontStyle: FontStyle.italic,
              height: 1.5,
            ),
          ),
          const Divider(height: 28),
          const Text(
            'Apakah sudah dicoba dan gangguan masih ada?',
            style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
          ),
          if (likelyNeedsVisit)
            const Padding(
              padding: EdgeInsets.only(top: 6),
              child: Text(
                'Gangguan seperti ini biasanya tetap butuh kunjungan '
                'teknisi, meski sudah restart.',
                style: TextStyle(color: _muted, height: 1.5),
              ),
            ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: FilledButton(
                  onPressed: onStillIssue,
                  style: FilledButton.styleFrom(
                    backgroundColor: _indihomeRed,
                    padding: const EdgeInsets.symmetric(vertical: 13),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                  child: const Text(
                    'Masih Ada Gangguan',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton(
                  onPressed: onResolved,
                  style: OutlinedButton.styleFrom(
                    side: const BorderSide(color: _green),
                    foregroundColor: _green,
                    padding: const EdgeInsets.symmetric(vertical: 13),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                  child: const Text(
                    'Sudah Teratasi',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// Kartu teknisi yang ditugaskan — hanya tampil kalau pelanggan
/// menjawab gangguan masih ada di triase.
/// Kartu teknisi yang ditugaskan.
///
/// Privasi: nomor HP teknisi TIDAK ditampilkan — hanya nama dan
/// sektor. Kalau onChat diberikan (layar Lacak Laporan, tiket sudah
/// dibuat), tampil tombol "Chat dengan Teknisi" yang membuka chat di
/// dalam aplikasi. Kalau onChat null (langkah 4, tiket belum dibuat),
/// tampil catatan bahwa chat tersedia setelah laporan dibuat.
class _TechnicianCard extends StatelessWidget {
  const _TechnicianCard({required this.technician, this.onChat});

  final TechnicianInfo? technician;
  final VoidCallback? onChat;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: _line),
        boxShadow: const [
          BoxShadow(
            color: Color(0x0A101828),
            blurRadius: 8,
            offset: Offset(0, 2),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.engineering_outlined, size: 18, color: _navy),
              SizedBox(width: 8),
              Text(
                'TEKNISI YANG DITUGASKAN',
                style: TextStyle(
                  color: _muted,
                  fontWeight: FontWeight.w700,
                  fontSize: 11,
                  letterSpacing: 0.6,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (technician != null) ...[
            Text(
              technician!.nama,
              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 17),
            ),
            const SizedBox(height: 4),
            Text(
              'Sektor ${technician!.sektor}',
              style: const TextStyle(color: _muted),
            ),
            const SizedBox(height: 6),
            const Text(
              'Teknisi di atas adalah teknisi terakhir yang menangani '
              'laporan Anda, bukan teknisi tetap.',
              style: TextStyle(
                color: _muted,
                fontSize: 12,
                fontStyle: FontStyle.italic,
                height: 1.5,
              ),
            ),
            const SizedBox(height: 14),
            if (onChat != null)
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed: onChat,
                  icon: const Icon(Icons.chat_outlined, size: 18),
                  label: const Text(
                    'Chat dengan Teknisi',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                  style: FilledButton.styleFrom(
                    backgroundColor: _navy,
                    padding: const EdgeInsets.symmetric(vertical: 13),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                ),
              )
            else
              const Text(
                'Chat dengan teknisi tersedia setelah laporan dibuat.',
                style: TextStyle(color: _muted, height: 1.5),
              ),
          ] else ...[
            const Text(
              'Teknisi akan ditentukan oleh tim Cideng',
              style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
            ),
            const SizedBox(height: 6),
            const Text(
              'Data kami belum mencatat teknisi untuk nomor ini. Tim '
              'Cideng akan menugaskan teknisi dan menghubungi Anda '
              'setelah laporan ini diteruskan.',
              style: TextStyle(color: _muted, height: 1.5),
            ),
            const SizedBox(height: 14),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                onPressed: null,
                icon: const Icon(Icons.chat_outlined, size: 18),
                label: const Text(
                  'Chat dengan Teknisi',
                  style: TextStyle(fontWeight: FontWeight.w700),
                ),
                style: FilledButton.styleFrom(
                  padding: const EdgeInsets.symmetric(vertical: 13),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(10),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 8),
            const Text(
              'Teknisi belum ditugaskan — chat tersedia setelah '
              'teknisi ditugaskan.',
              style: TextStyle(color: _muted, height: 1.5),
            ),
          ],
        ],
      ),
    );
  }
}

/// Kartu ringkas tiket yang baru dibuat (langkah 4).
class _TicketMiniCard extends StatelessWidget {
  const _TicketMiniCard({required this.ticket});

  final TicketInfo ticket;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFFECFDF3),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: const Color(0xFFABEFC6)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.confirmation_number_outlined,
                  size: 18, color: _green),
              SizedBox(width: 8),
              Text(
                'LAPORAN DIBUAT',
                style: TextStyle(
                  color: _muted,
                  fontWeight: FontWeight.w700,
                  fontSize: 11,
                  letterSpacing: 0.6,
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Text(
            ticket.ticketId,
            style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18),
          ),
          const SizedBox(height: 4),
          Text(
            'Status: ${_ticketStatusLabels[ticket.status] ?? ticket.status} '
            '— simpan nomor tiket ini untuk melacak laporan Anda.',
            style: const TextStyle(color: _muted, height: 1.5),
          ),
        ],
      ),
    );
  }
}

/// Layar Lacak Laporan: detail tiket + timeline progres 5 status.
///
/// Timeline: status yang sudah dilewati tercentang (merah), status
/// aktif disorot (biru gelap + label tebal), sisanya abu-abu.
/// Tombol refresh memanggil GET /tickets/{id} lagi — progres yang
/// diubah teknisi dari panel web dummy langsung terlihat di sini.
/// Layar Lacak Laporan: detail tiket + timeline progres 6 status.
/// snOntAwal (opsional) adalah SN ONT dari data master — dipakai
/// sebagai referensi di seksi foto ("SN ONT tercatat di data").
class TrackTicketScreen extends StatefulWidget {
  const TrackTicketScreen({super.key, required this.ticket, this.snOntAwal});

  final TicketInfo ticket;
  final String? snOntAwal;

  @override
  State<TrackTicketScreen> createState() => _TrackTicketScreenState();
}

class _TrackTicketScreenState extends State<TrackTicketScreen> {
  late TicketInfo _ticket;
  bool _refreshing = false;
  bool _loading = true;
  String? _error;

  // Konfirmasi pelanggan setelah SELESAI.
  bool _confirming = false;
  String? _confirmError;

  // Dokumentasi perangkat (foto SN ONT lama/baru).
  List<TicketPhoto> _photos = [];
  bool _loadingPhotos = true;
  String? _photosError;
  String? _uploadingJenis;
  String? _uploadError;
  final TextEditingController _snLamaController = TextEditingController();
  final TextEditingController _snBaruController = TextEditingController();
  final ImagePicker _picker = ImagePicker();

  // Riwayat perbaikan sebelumnya untuk nomor yang sama (tiket lain
  // yang sudah ditutup teknisi).
  List<TicketInfo> _history = [];
  bool _loadingHistory = true;

  @override
  void initState() {
    super.initState();
    _ticket = widget.ticket;
    // PERBAIKAN BUG: layar ini dulu menampilkan data tiket yang
    // dioper dari layar sebelumnya (bisa basi — mis. status masih
    // awal padahal di sistem sudah SELESAI). Sekarang layar selalu
    // mengambil data segar dari server begitu dibuka, dan menampilkan
    // loading sebentar selagi menunggu.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _refresh();
      _loadPhotos();
      _loadHistory();
    });
  }

  @override
  void dispose() {
    _snLamaController.dispose();
    _snBaruController.dispose();
    super.dispose();
  }

  Future<void> _refresh() async {
    setState(() {
      _refreshing = true;
      _error = null;
    });
    try {
      final response = await http
          .get(Uri.parse('$_apiBaseUrl/tickets/${_ticket.ticketId}'))
          .timeout(const Duration(seconds: 15));
      if (!mounted) return;
      if (response.statusCode == 200) {
        setState(() {
          _ticket = TicketInfo.fromJson(
            jsonDecode(response.body) as Map<String, dynamic>,
          );
        });
      } else {
        setState(() {
          _error = 'Server menjawab ${response.statusCode}. Coba lagi.';
        });
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _error = 'Tidak dapat terhubung ke server. Coba lagi.';
      });
    } finally {
      if (mounted) {
        setState(() {
          _refreshing = false;
          _loading = false;
        });
      }
    }
  }

  /// Riwayat perbaikan sebelumnya untuk nomor internet tiket ini:
  /// tiket lain yang sudah ditutup teknisi (punya penutupan).
  /// Kalau gagal, riwayat diam-diam kosong — bukan error utama.
  Future<void> _loadHistory() async {
    try {
      final response = await http
          .get(Uri.parse(
              '$_apiBaseUrl/tickets?service_no=${_ticket.serviceNo}'))
          .timeout(const Duration(seconds: 15));
      if (!mounted) return;
      if (response.statusCode == 200) {
        final items = (jsonDecode(response.body) as List<dynamic>)
            .map((e) => TicketInfo.fromJson(e as Map<String, dynamic>))
            .where((t) =>
                t.penutupan != null && t.ticketId != _ticket.ticketId)
            .toList();
        setState(() => _history = items);
      }
    } catch (_) {
      // Riwayat gagal dimuat: biarkan kosong, jangan halangi layar.
    } finally {
      if (mounted) setState(() => _loadingHistory = false);
    }
  }

  /// Konfirmasi pelanggan setelah status SELESAI.
  /// teratasi=true  -> TERKONFIRMASI (tiket tertutup, final).
  /// teratasi=false -> kembali ke DALAM_PERJALANAN + pesan otomatis
  /// di chat tiket (backend yang mengirimkannya).
  Future<void> _confirm(bool teratasi) async {
    if (_confirming) return;
    setState(() {
      _confirming = true;
      _confirmError = null;
    });
    try {
      final response = await http
          .patch(
            Uri.parse('$_apiBaseUrl/tickets/${_ticket.ticketId}/confirm'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'teratasi': teratasi}),
          )
          .timeout(const Duration(seconds: 15));
      if (!mounted) return;
      if (response.statusCode == 200) {
        setState(() {
          _ticket = TicketInfo.fromJson(
            jsonDecode(response.body) as Map<String, dynamic>,
          );
        });
      } else {
        setState(() {
          _confirmError =
              'Konfirmasi gagal (server menjawab ${response.statusCode}).';
        });
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _confirmError = 'Tidak dapat terhubung ke server. Coba lagi.';
      });
    } finally {
      if (mounted) setState(() => _confirming = false);
    }
  }

  /// Ambil daftar foto dokumentasi perangkat untuk tiket ini.
  Future<void> _loadPhotos() async {
    setState(() {
      _loadingPhotos = true;
      _photosError = null;
    });
    try {
      final response = await http
          .get(Uri.parse('$_apiBaseUrl/tickets/${_ticket.ticketId}/photos'))
          .timeout(const Duration(seconds: 15));
      if (!mounted) return;
      if (response.statusCode == 200) {
        final list = jsonDecode(response.body) as List<dynamic>;
        setState(() {
          _photos = list
              .map((e) => TicketPhoto.fromJson(e as Map<String, dynamic>))
              .toList();
        });
      } else {
        setState(() {
          _photosError = 'Foto tidak dapat dimuat.';
        });
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _photosError = 'Foto tidak dapat dimuat.';
      });
    } finally {
      if (mounted) setState(() => _loadingPhotos = false);
    }
  }

  /// Foto terbaru untuk satu jenis ("sn_lama"/"sn_baru"), atau null.
  TicketPhoto? _photoFor(String jenis) {
    TicketPhoto? found;
    for (final p in _photos) {
      if (p.jenis == jenis) found = p;
    }
    return found;
  }

  /// Pilih foto dari kamera atau galeri, lalu unggah ke server.
  Future<void> _pickAndUpload(String jenis) async {
    final source = await showDialog<ImageSource>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(
          jenis == 'sn_lama'
              ? 'Foto SN ONT Lama'
              : 'Foto SN ONT Baru',
        ),
        content: const Text('Ambil foto dari kamera atau galeri?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(ImageSource.camera),
            child: const Text('Kamera'),
          ),
          TextButton(
            onPressed: () => Navigator.of(context).pop(ImageSource.gallery),
            child: const Text('Galeri'),
          ),
        ],
      ),
    );
    if (source == null) return;
    final picked = await _picker.pickImage(
      source: source,
      maxWidth: 1600,
      imageQuality: 85,
    );
    if (picked == null) return;
    await _uploadPhoto(jenis, picked);
  }

  Future<void> _uploadPhoto(String jenis, XFile file) async {
    final snTertulis = (jenis == 'sn_lama'
            ? _snLamaController.text
            : _snBaruController.text)
        .trim();
    setState(() {
      _uploadingJenis = jenis;
      _uploadError = null;
    });
    try {
      final request = http.MultipartRequest(
        'POST',
        Uri.parse('$_apiBaseUrl/tickets/${_ticket.ticketId}/photos'),
      );
      request.fields['jenis'] = jenis;
      if (snTertulis.isNotEmpty) {
        request.fields['sn_tertulis'] = snTertulis;
      }
      request.files.add(
        await http.MultipartFile.fromPath('file', file.path),
      );
      final streamed = await request.send().timeout(
            const Duration(seconds: 30),
          );
      final response = await http.Response.fromStream(streamed);
      if (!mounted) return;
      if (response.statusCode == 201) {
        await _loadPhotos();
      } else {
        // Tampilkan alasan dari server (mis. "Ukuran foto maksimal
        // 5 MB."), bukan cuma kode status — supaya jelas kenapa gagal.
        var detail =
            'Foto gagal diunggah (server menjawab ${response.statusCode}).';
        try {
          final body = jsonDecode(response.body);
          if (body is Map && body['detail'] is String) {
            detail = 'Foto gagal diunggah: ${body['detail']}';
          }
        } catch (_) {}
        setState(() {
          _uploadError = detail;
        });
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _uploadError = 'Foto gagal diunggah. Periksa koneksi ke server.';
      });
    } finally {
      if (mounted) setState(() => _uploadingJenis = null);
    }
  }

  /// Buka layar chat dengan teknisi (chat di dalam aplikasi, bukan
  /// WhatsApp — privasi: nomor HP tidak dipertukarkan).
  void _openChat() {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => TicketChatScreen(
          ticketId: _ticket.ticketId,
          technicianName: _ticket.teknisi?.nama,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    // Selagi data segar pertama kali dimuat, tampilkan loading —
    // jangan tampilkan data tiket lama yang bisa basi.
    if (_loading) {
      return Scaffold(
        appBar: AppBar(
          title: const Text(
            'Lacak Laporan',
            style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
          ),
        ),
        body: const Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              CircularProgressIndicator(color: _indihomeRed),
              SizedBox(height: 16),
              Text('Memuat progres laporan...'),
            ],
          ),
        ),
      );
    }
    final tech = _ticket.teknisi;
    final currentIndex = _ticketStatuses.indexOf(_ticket.status);
    final isSelesai = _ticket.status == 'SELESAI';
    final isTerkonfirmasi = _ticket.status == 'TERKONFIRMASI';
    return Scaffold(
      appBar: AppBar(
        title: const Text(
          'Lacak Laporan',
          style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
        ),
        actions: [
          IconButton(
            icon: _refreshing
                ? const SizedBox(
                    width: 20,
                    height: 20,
                    child: CircularProgressIndicator(
                      strokeWidth: 2.5,
                      color: Colors.white,
                    ),
                  )
                : const Icon(Icons.refresh),
            tooltip: 'Perbarui progres',
            onPressed: _refreshing ? null : _refresh,
          ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              _ticket.ticketId,
              style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 20),
            ),
            const SizedBox(height: 4),
            Text(
              'Dibuat ${formatWaktu(_ticket.dibuatPada)}',
              style: const TextStyle(color: _muted),
            ),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: _surface,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: _line),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _CustomerRow(
                    label: 'Nomor internet',
                    value: _ticket.serviceNo,
                  ),
                  _CustomerRow(
                    label: 'Nama',
                    value: _ticket.customerName ?? 'Tidak tercatat',
                  ),
                  _CustomerRow(label: 'Alamat', value: _ticket.alamat),
                  _CustomerRow(label: 'Gangguan', value: _ticket.kelasLabel),
                  if (tech != null)
                    _CustomerRow(
                      label: 'Teknisi',
                      value: '${tech.nama} (Sektor ${tech.sektor})',
                    )
                  else
                    const _CustomerRow(
                      label: 'Teknisi',
                      value: 'Akan ditentukan oleh tim Cideng',
                    ),
                ],
              ),
            ),
            const SizedBox(height: 20),
            const Text(
              'PROGRES LAPORAN',
              style: TextStyle(
                color: _muted,
                fontWeight: FontWeight.w700,
                fontSize: 11,
                letterSpacing: 0.6,
              ),
            ),
            const SizedBox(height: 12),
            _TicketTimeline(ticket: _ticket, currentIndex: currentIndex),
            if (isTerkonfirmasi) ...[
              const SizedBox(height: 4),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: const Color(0xFFECFDF3),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: const Color(0xFFA6F4C5)),
                ),
                child: const Text(
                  'Laporan selesai dan sudah Anda konfirmasi. '
                  'Terima kasih — tiket ini tertutup.',
                  style: TextStyle(
                    color: Color(0xFF027A48),
                    fontWeight: FontWeight.w600,
                    height: 1.5,
                  ),
                ),
              ),
            ],
            if (isSelesai) ...[
              const SizedBox(height: 4),
              _ConfirmationCard(
                confirming: _confirming,
                error: _confirmError,
                onYa: () => _confirm(true),
                onBelum: () => _confirm(false),
              ),
            ],
            if (_ticket.penutupan != null) ...[
              const SizedBox(height: 20),
              const Text(
                'HASIL PERBAIKAN',
                style: TextStyle(
                  color: _muted,
                  fontWeight: FontWeight.w700,
                  fontSize: 11,
                  letterSpacing: 0.6,
                ),
              ),
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: _surface,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: _line),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _CustomerRow(
                      label: 'Gangguan',
                      value: _ticket.penutupan!.gangguanLabel,
                    ),
                    _CustomerRow(
                      label: 'Penyebab',
                      value: _ticket.penutupan!.penyebab,
                    ),
                    _CustomerRow(
                      label: 'Tindakan',
                      value: _ticket.penutupan!.tindakan,
                    ),
                    _CustomerRow(
                      label: 'Ditutup oleh',
                      value: _ticket.penutupan!.ditutupOleh ?? 'Teknisi',
                    ),
                    _CustomerRow(
                      label: 'Waktu selesai',
                      value: formatWaktu(_ticket.penutupan!.waktuSelesai),
                    ),
                  ],
                ),
              ),
            ],
            if (_history.isNotEmpty) ...[
              const SizedBox(height: 20),
              _HistoryCard(history: _history),
            ],
            if (_error != null) ...[
              const SizedBox(height: 12),
              Text(_error!, style: const TextStyle(color: _indihomeRed)),
            ],
            const SizedBox(height: 20),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton.icon(
                onPressed: _refreshing ? null : _refresh,
                icon: const Icon(Icons.refresh, size: 18),
                label: const Text(
                  'Perbarui Progres',
                  style: TextStyle(fontWeight: FontWeight.w700),
                ),
                style: OutlinedButton.styleFrom(
                  side: const BorderSide(color: _navy),
                  foregroundColor: _navy,
                  padding: const EdgeInsets.symmetric(vertical: 13),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(10),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 12),
            _TechnicianCard(
              technician: tech,
              onChat: tech == null ? null : _openChat,
            ),
            const SizedBox(height: 20),
            _PhotoSection(
              photos: _photos,
              loadingPhotos: _loadingPhotos,
              photosError: _photosError,
              uploadingJenis: _uploadingJenis,
              uploadError: _uploadError,
              snOntAwal: widget.snOntAwal,
              snLamaController: _snLamaController,
              snBaruController: _snBaruController,
              photoFor: _photoFor,
              onPick: _pickAndUpload,
            ),
            const SizedBox(height: 12),
            const Text(
              'Progres diperbarui oleh teknisi dari panel demo. Kalau '
              'status belum berubah, ketuk "Perbarui Progres". Chat '
              'dengan teknisi ada di dalam aplikasi ini — nomor HP '
              'tidak dipertukarkan.',
              style: TextStyle(color: _muted, height: 1.5),
            ),
          ],
        ),
      ),
    );
  }
}

/// Kartu konfirmasi pelanggan setelah status SELESAI.
/// "Ya, sudah teratasi" -> TERKONFIRMASI (tiket tertutup).
/// "Belum, masih gangguan" -> kembali ke DALAM_PERJALANAN + pesan
/// otomatis di chat tiket.
class _ConfirmationCard extends StatelessWidget {
  const _ConfirmationCard({
    required this.confirming,
    required this.error,
    required this.onYa,
    required this.onBelum,
  });

  final bool confirming;
  final String? error;
  final VoidCallback onYa;
  final VoidCallback onBelum;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: _line),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.help_outline, size: 18, color: _navy),
              SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Apakah gangguan sudah teratasi?',
                  style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          const Text(
            'Teknisi sudah menyelesaikan kunjungan. Mohon konfirmasi '
            'apakah internet Anda sudah normal kembali.',
            style: TextStyle(color: _muted, height: 1.5),
          ),
          const SizedBox(height: 14),
          Row(
            children: [
              Expanded(
                child: FilledButton(
                  onPressed: confirming ? null : onYa,
                  style: FilledButton.styleFrom(
                    backgroundColor: _indihomeRed,
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                  child: confirming
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            color: Colors.white,
                          ),
                        )
                      : const Text(
                          'Ya, sudah teratasi',
                          style: TextStyle(fontWeight: FontWeight.w700),
                        ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton(
                  onPressed: confirming ? null : onBelum,
                  style: OutlinedButton.styleFrom(
                    side: const BorderSide(color: _navy),
                    foregroundColor: _navy,
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                  child: const Text(
                    'Belum, masih gangguan',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
              ),
            ],
          ),
          if (error != null) ...[
            const SizedBox(height: 8),
            Text(error!, style: const TextStyle(color: _indihomeRed)),
          ],
        ],
      ),
    );
  }
}

/// Seksi "Dokumentasi Perangkat" — foto SN ONT sebelum dan sesudah
/// penggantian modem. Foto bisa diunggah pelanggan (dari layar ini)
/// maupun teknisi (dari panel web dummy). Nomor SN boleh juga
/// diketik, supaya SN lama vs baru bisa dibandingkan — modem yang
/// diganti pasti SN-nya beda.
class _PhotoSection extends StatelessWidget {
  const _PhotoSection({
    required this.photos,
    required this.loadingPhotos,
    required this.photosError,
    required this.uploadingJenis,
    required this.uploadError,
    required this.snOntAwal,
    required this.snLamaController,
    required this.snBaruController,
    required this.photoFor,
    required this.onPick,
  });

  final List<TicketPhoto> photos;
  final bool loadingPhotos;
  final String? photosError;
  final String? uploadingJenis;
  final String? uploadError;
  final String? snOntAwal;
  final TextEditingController snLamaController;
  final TextEditingController snBaruController;
  final TicketPhoto? Function(String jenis) photoFor;
  final void Function(String jenis) onPick;

  /// Nomor SN yang tersedia untuk satu jenis: yang diketik di kolom
  /// lebih diutamakan, lalu yang tersimpan bersama foto.
  String? _snUntuk(String jenis, TextEditingController controller) {
    final typed = controller.text.trim();
    if (typed.isNotEmpty) return typed;
    return photoFor(jenis)?.snTertulis;
  }

  @override
  Widget build(BuildContext context) {
    final snLama = _snUntuk('sn_lama', snLamaController);
    final snBaru = _snUntuk('sn_baru', snBaruController);
    final bothSn = snLama != null &&
        snLama.isNotEmpty &&
        snBaru != null &&
        snBaru.isNotEmpty;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'DOKUMENTASI PERANGKAT',
          style: TextStyle(
            color: _muted,
            fontWeight: FontWeight.w700,
            fontSize: 11,
            letterSpacing: 0.6,
          ),
        ),
        const SizedBox(height: 6),
        const Text(
          'Bila modem diganti, foto SN ONT sebelum dan sesudah '
          'penggantian. Nomor SN boleh juga diketik supaya lama dan '
          'baru bisa dibandingkan.',
          style: TextStyle(color: _muted, height: 1.5),
        ),
        if (snOntAwal != null && snOntAwal!.isNotEmpty) ...[
          const SizedBox(height: 8),
          Text(
            'SN ONT tercatat di data: $snOntAwal',
            style: const TextStyle(fontWeight: FontWeight.w600, height: 1.5),
          ),
        ],
        const SizedBox(height: 12),
        if (loadingPhotos)
          const Center(
            child: Padding(
              padding: EdgeInsets.symmetric(vertical: 12),
              child: CircularProgressIndicator(color: _indihomeRed),
            ),
          )
        else ...[
          _PhotoSlot(
            title: 'Foto SN ONT Lama (sebelum ganti)',
            jenis: 'sn_lama',
            photo: photoFor('sn_lama'),
            controller: snLamaController,
            uploading: uploadingJenis == 'sn_lama',
            onPick: onPick,
          ),
          const SizedBox(height: 12),
          _PhotoSlot(
            title: 'Foto SN ONT Baru (sesudah ganti)',
            jenis: 'sn_baru',
            photo: photoFor('sn_baru'),
            controller: snBaruController,
            uploading: uploadingJenis == 'sn_baru',
            onPick: onPick,
          ),
          if (bothSn) ...[
            const SizedBox(height: 12),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: _surface,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: _line),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('SN lama: $snLama',
                      style: const TextStyle(height: 1.5)),
                  Text('SN baru: $snBaru',
                      style: const TextStyle(height: 1.5)),
                  const SizedBox(height: 4),
                  Text(
                    snLama.toUpperCase() != snBaru.toUpperCase()
                        ? 'Berbeda — sesuai penggantian modem.'
                        : 'Sama — periksa kembali foto dan nomor SN.',
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      height: 1.5,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ],
        if (photosError != null) ...[
          const SizedBox(height: 8),
          Text(photosError!, style: const TextStyle(color: _indihomeRed)),
        ],
        if (uploadError != null) ...[
          const SizedBox(height: 8),
          Text(uploadError!, style: const TextStyle(color: _indihomeRed)),
        ],
      ],
    );
  }
}

/// Satu slot foto: thumbnail (atau placeholder), kolom ketik nomor
/// SN, dan tombol pilih foto (kamera/galeri).
class _PhotoSlot extends StatelessWidget {
  const _PhotoSlot({
    required this.title,
    required this.jenis,
    required this.photo,
    required this.controller,
    required this.uploading,
    required this.onPick,
  });

  final String title;
  final String jenis;
  final TicketPhoto? photo;
  final TextEditingController controller;
  final bool uploading;
  final void Function(String jenis) onPick;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: _line),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
          ),
          const SizedBox(height: 10),
          if (photo != null)
            GestureDetector(
              onTap: () {
                showDialog(
                  context: context,
                  builder: (_) => Dialog(
                    child: InteractiveViewer(
                      child: Image.network(
                        '$_apiBaseUrl${photo!.url}',
                        fit: BoxFit.contain,
                      ),
                    ),
                  ),
                );
              },
              child: ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: Image.network(
                  '$_apiBaseUrl${photo!.url}',
                  height: 160,
                  width: double.infinity,
                  fit: BoxFit.cover,
                  errorBuilder: (_, __, ___) => Container(
                    height: 160,
                    color: _surface,
                    alignment: Alignment.center,
                    child: const Text(
                      'Foto tidak dapat ditampilkan',
                      style: TextStyle(color: _muted),
                    ),
                  ),
                ),
              ),
            )
          else
            Container(
              height: 120,
              width: double.infinity,
              decoration: BoxDecoration(
                color: _surface,
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: _line),
              ),
              alignment: Alignment.center,
              child: const Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(Icons.photo_camera_outlined, color: _muted, size: 28),
                  SizedBox(height: 6),
                  Text(
                    'Belum ada foto',
                    style: TextStyle(color: _muted),
                  ),
                ],
              ),
            ),
          if (photo != null) ...[
            const SizedBox(height: 6),
            Text(
              'Diunggah ${formatWaktu(photo!.waktu)}'
              '${photo!.snTertulis != null ? ' — SN: ${photo!.snTertulis}' : ''}',
              style: const TextStyle(color: _muted, fontSize: 12.5),
            ),
          ],
          const SizedBox(height: 10),
          TextField(
            controller: controller,
            textCapitalization: TextCapitalization.characters,
            decoration: InputDecoration(
              hintText: 'Ketik nomor SN (opsional)',
              hintStyle: const TextStyle(color: _muted),
              contentPadding: const EdgeInsets.symmetric(
                horizontal: 14,
                vertical: 11,
              ),
              filled: true,
              fillColor: _surface,
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(10),
                borderSide: BorderSide.none,
              ),
            ),
          ),
          const SizedBox(height: 10),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton.icon(
              onPressed: uploading ? null : () => onPick(jenis),
              icon: uploading
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.add_a_photo_outlined, size: 18),
              label: Text(
                uploading
                    ? 'Mengunggah...'
                    : photo == null
                        ? 'Pilih Foto'
                        : 'Ganti Foto',
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              style: OutlinedButton.styleFrom(
                side: const BorderSide(color: _navy),
                foregroundColor: _navy,
                padding: const EdgeInsets.symmetric(vertical: 11),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(10),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Layar chat dengan teknisi — chat di dalam aplikasi INDICARE,
/// bukan WhatsApp (privasi: nomor HP pelanggan dan teknisi tidak
/// dipertukarkan). Pesan diambil lewat GET /tickets/{id}/messages
/// dengan polling tiap 5 detik (tidak ada WebSocket); pesan dikirim
/// lewat POST /tickets/{id}/messages sebagai "pelanggan". Balasan
/// teknisi dikirim dari kotak chat di panel teknisi web dummy.
class TicketChatScreen extends StatefulWidget {
  const TicketChatScreen({
    super.key,
    required this.ticketId,
    this.technicianName,
  });

  final String ticketId;
  final String? technicianName;

  @override
  State<TicketChatScreen> createState() => _TicketChatScreenState();
}

/// Satu pesan chat tiket.
class _TicketChatMessage {
  const _TicketChatMessage({
    required this.pengirim,
    required this.teks,
    required this.waktu,
  });

  factory _TicketChatMessage.fromJson(Map<String, dynamic> json) {
    return _TicketChatMessage(
      pengirim: json['pengirim'] as String? ?? '',
      teks: json['teks'] as String? ?? '',
      waktu: json['waktu'] as String? ?? '',
    );
  }

  final String pengirim;
  final String teks;
  final String waktu;
}

class _TicketChatScreenState extends State<TicketChatScreen> {
  List<_TicketChatMessage> _messages = [];
  final TextEditingController _controller = TextEditingController();
  final ScrollController _scrollController = ScrollController();
  Timer? _pollTimer;
  bool _sending = false;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadMessages();
    _pollTimer = Timer.periodic(const Duration(seconds: 5), (_) {
      if (mounted) _loadMessages(silent: true);
    });
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    _controller.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  Future<void> _loadMessages({bool silent = false}) async {
    if (!silent) setState(() => _loading = true);
    try {
      final response = await http
          .get(Uri.parse('$_apiBaseUrl/tickets/${widget.ticketId}/messages'))
          .timeout(const Duration(seconds: 15));
      if (!mounted) return;
      if (response.statusCode == 200) {
        final list = (jsonDecode(response.body) as List<dynamic>)
            .map((e) => _TicketChatMessage.fromJson(e as Map<String, dynamic>))
            .toList();
        setState(() {
          _messages = list;
          _error = null;
          _loading = false;
        });
        _scrollToBottom();
      } else {
        setState(() {
          _error = 'Server menjawab ${response.statusCode}. Coba lagi.';
          _loading = false;
        });
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _error = 'Tidak dapat terhubung ke server. Coba lagi.';
        _loading = false;
      });
    }
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _send() async {
    final text = _controller.text.trim();
    if (text.isEmpty || _sending) return;
    setState(() => _sending = true);
    try {
      final response = await http
          .post(
            Uri.parse(
                '$_apiBaseUrl/tickets/${widget.ticketId}/messages'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'pengirim': 'pelanggan', 'teks': text}),
          )
          .timeout(const Duration(seconds: 15));
      if (!mounted) return;
      if (response.statusCode == 201) {
        _controller.clear();
        await _loadMessages(silent: true);
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              'Pesan gagal dikirim (server menjawab '
              '${response.statusCode}).',
            ),
          ),
        );
      }
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Tidak dapat terhubung ke server. Coba lagi.'),
        ),
      );
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final techName = widget.technicianName;
    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Chat dengan Teknisi',
              style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
            ),
            Text(
              techName == null
                  ? widget.ticketId
                  : '$techName — ${widget.ticketId}',
              style: const TextStyle(fontSize: 12, color: Colors.white70),
            ),
          ],
        ),
      ),
      body: Column(
        children: [
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator())
                : _error != null && _messages.isEmpty
                    ? Center(
                        child: Padding(
                          padding: const EdgeInsets.all(24),
                          child: Text(
                            _error!,
                            textAlign: TextAlign.center,
                            style: const TextStyle(color: _indihomeRed),
                          ),
                        ),
                      )
                    : _messages.isEmpty
                        ? const Center(
                            child: Padding(
                              padding: EdgeInsets.all(24),
                              child: Text(
                                'Belum ada pesan. Tulis pesan pertama '
                                'Anda untuk teknisi di bawah.',
                                textAlign: TextAlign.center,
                                style: TextStyle(color: _muted, height: 1.5),
                              ),
                            ),
                          )
                        : Container(
                            color: _surface,
                            child: ListView.builder(
                              controller: _scrollController,
                              padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
                              itemCount: _messages.length,
                              itemBuilder: (context, index) {
                                final msg = _messages[index];
                                final fromUser = msg.pengirim == 'pelanggan';
                                return Align(
                                  alignment: fromUser
                                      ? Alignment.centerRight
                                      : Alignment.centerLeft,
                                  child: Container(
                                    constraints: BoxConstraints(
                                      maxWidth:
                                          MediaQuery.of(context).size.width *
                                              0.82,
                                    ),
                                    margin: const EdgeInsets.only(bottom: 10),
                                    padding: const EdgeInsets.symmetric(
                                      horizontal: 14,
                                      vertical: 11,
                                    ),
                                    decoration: BoxDecoration(
                                      color: fromUser ? _navy : Colors.white,
                                      borderRadius: BorderRadius.only(
                                        topLeft: const Radius.circular(16),
                                        topRight: const Radius.circular(16),
                                        bottomLeft: Radius.circular(
                                            fromUser ? 16 : 4),
                                        bottomRight: Radius.circular(
                                            fromUser ? 4 : 16),
                                      ),
                                      border: fromUser
                                          ? null
                                          : Border.all(color: _line),
                                    ),
                                    child: Column(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          msg.teks,
                                          style: TextStyle(
                                            color: fromUser
                                                ? Colors.white
                                                : _ink,
                                          ),
                                        ),
                                        const SizedBox(height: 4),
                                        Text(
                                          formatWaktu(msg.waktu),
                                          style: TextStyle(
                                            fontSize: 11,
                                            color: fromUser
                                                ? Colors.white70
                                                : _muted,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                );
                              },
                            ),
                          ),
          ),
          if (_error != null && _messages.isNotEmpty)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
              child: Text(
                _error!,
                style: const TextStyle(color: _indihomeRed, fontSize: 12.5),
              ),
            ),
          _Composer(
            controller: _controller,
            sending: _sending,
            onSend: _send,
            hintText: 'Tulis pesan untuk teknisi...',
          ),
        ],
      ),
    );
  }
}

/// Timeline vertikal 5 status tiket.
class _TicketTimeline extends StatelessWidget {
  const _TicketTimeline({required this.ticket, required this.currentIndex});

  final TicketInfo ticket;
  final int currentIndex;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: List.generate(_ticketStatuses.length, (index) {
        final code = _ticketStatuses[index];
        final label = _ticketStatusLabels[code] ?? code;
        final isDone = index < currentIndex;
        final isCurrent = index == currentIndex;
        final isLast = index == _ticketStatuses.length - 1;
        final waktu = ticket.waktuUntuk(code);
        final circleColor = isDone
            ? _indihomeRed
            : isCurrent
                ? _navy
                : _line;
        return Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Column(
              children: [
                Container(
                  width: 28,
                  height: 28,
                  decoration: BoxDecoration(
                    color: isDone || isCurrent ? circleColor : Colors.white,
                    shape: BoxShape.circle,
                    border: Border.all(color: circleColor, width: 1.5),
                  ),
                  alignment: Alignment.center,
                  child: isDone
                      ? const Icon(Icons.check, size: 15, color: Colors.white)
                      : Text(
                          '${index + 1}',
                          style: TextStyle(
                            color: isCurrent ? Colors.white : _muted,
                            fontWeight: FontWeight.w700,
                            fontSize: 13,
                          ),
                        ),
                ),
                if (!isLast)
                  Container(
                    width: 1.5,
                    height: 28,
                    color: index < currentIndex ? _indihomeRed : _line,
                  ),
              ],
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Padding(
                padding: const EdgeInsets.only(top: 4, bottom: 20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      label,
                      style: TextStyle(
                        fontWeight:
                            isCurrent ? FontWeight.w800 : FontWeight.w600,
                        fontSize: 15,
                        color: isDone || isCurrent ? _ink : _muted,
                      ),
                    ),
                    if (waktu != null)
                      Text(
                        formatWaktu(waktu),
                        style: const TextStyle(color: _muted, fontSize: 12.5),
                      )
                    else if (isCurrent)
                      const Text(
                        'Sedang berjalan',
                        style: TextStyle(color: _muted, fontSize: 12.5),
                      ),
                  ],
                ),
              ),
            ),
          ],
        );
      }),
    );
  }
}

class _ResetButton extends StatelessWidget {
  const _ResetButton({required this.onPressed});

  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: double.infinity,
      child: OutlinedButton(
        onPressed: onPressed,
        style: OutlinedButton.styleFrom(
          side: const BorderSide(color: _navy),
          foregroundColor: _navy,
          padding: const EdgeInsets.symmetric(vertical: 14),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
        ),
        child: const Text(
          'Buat Laporan Baru',
          style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
        ),
      ),
    );
  }
}

class _MessageBubble extends StatelessWidget {
  const _MessageBubble({required this.message});

  final ChatMessage message;

  @override
  Widget build(BuildContext context) {
    final alignment =
        message.fromUser ? Alignment.centerRight : Alignment.centerLeft;
    final bubbleColor = message.fromUser ? _navy : Colors.white;
    final textColor = message.fromUser ? Colors.white : _ink;

    return Align(
      alignment: alignment,
      child: Container(
        constraints: BoxConstraints(
          maxWidth: MediaQuery.of(context).size.width * 0.82,
        ),
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
        decoration: BoxDecoration(
          color: bubbleColor,
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(16),
            topRight: const Radius.circular(16),
            bottomLeft: Radius.circular(message.fromUser ? 16 : 4),
            bottomRight: Radius.circular(message.fromUser ? 4 : 16),
          ),
          border: message.fromUser
              ? null
              : Border.all(color: _line),
          boxShadow: message.fromUser
              ? null
              : const [
                  BoxShadow(
                    color: Color(0x0A101828),
                    blurRadius: 8,
                    offset: Offset(0, 2),
                  ),
                ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(message.text, style: TextStyle(color: textColor)),
            if (message.result != null) ...[
              const SizedBox(height: 10),
              _ClassificationCard(result: message.result!),
            ],
          ],
        ),
      ),
    );
  }
}

/// Kartu hasil klasifikasi: kelas, keyakinan, dan panduan penanganan.
class _ClassificationCard extends StatelessWidget {
  const _ClassificationCard({required this.result});

  final ClassificationResult result;

  @override
  Widget build(BuildContext context) {
    final info = _classInfo[result.predictedClass];
    final label = info?.label ?? result.predictedClass;
    final color = info?.color ?? _navy;
    final percent = (result.confidence * 100).toStringAsFixed(0);

    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: _surface,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: _line),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(Icons.assessment_outlined, size: 18, color: color),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  label,
                  style: TextStyle(
                    color: color,
                    fontWeight: FontWeight.w700,
                    fontSize: 14,
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(
                  color: color.withValues(alpha: 0.1),
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Text(
                  '$percent%',
                  style: TextStyle(
                    color: color,
                    fontWeight: FontWeight.w700,
                    fontSize: 12,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: result.confidence.clamp(0.0, 1.0).toDouble(),
              minHeight: 6,
              backgroundColor: _line,
              valueColor: AlwaysStoppedAnimation<Color>(color),
            ),
          ),
          if (result.guidanceSteps.isNotEmpty) ...[
            const SizedBox(height: 12),
            Text(
              result.guidanceTitle.toUpperCase(),
              style: const TextStyle(
                color: _muted,
                fontWeight: FontWeight.w700,
                fontSize: 11,
                letterSpacing: 0.6,
              ),
            ),
            const SizedBox(height: 6),
            ...result.guidanceSteps.asMap().entries.map(
                  (e) => Padding(
                    padding: const EdgeInsets.only(bottom: 5),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${e.key + 1}. ',
                          style: const TextStyle(
                            fontWeight: FontWeight.w700,
                            fontSize: 13.5,
                          ),
                        ),
                        Expanded(
                          child: Text(
                            e.value,
                            style: const TextStyle(fontSize: 13.5, height: 1.4),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
          ],
          if (result.guidanceNote.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                result.guidanceNote,
                style: const TextStyle(
                  color: _muted,
                  fontSize: 12,
                  fontStyle: FontStyle.italic,
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _TypingBubble extends StatelessWidget {
  const _TypingBubble();

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: const BorderRadius.only(
            topLeft: Radius.circular(16),
            topRight: Radius.circular(16),
            bottomLeft: Radius.circular(4),
            bottomRight: Radius.circular(16),
          ),
          border: Border.all(color: _line),
        ),
        child: const Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            _TypingDot(delay: 0),
            SizedBox(width: 5),
            _TypingDot(delay: 150),
            SizedBox(width: 5),
            _TypingDot(delay: 300),
          ],
        ),
      ),
    );
  }
}

class _TypingDot extends StatefulWidget {
  const _TypingDot({required this.delay});

  final int delay;

  @override
  State<_TypingDot> createState() => _TypingDotState();
}

class _TypingDotState extends State<_TypingDot>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    )..repeat();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) {
        final t =
            ((_controller.value * 900 - widget.delay) % 900) / 900;
        final opacity = t < 0.5 ? 0.35 + t : 1.35 - t;
        return Opacity(
          opacity: opacity.clamp(0.35, 1.0).toDouble(),
          child: const CircleAvatar(radius: 3.5, backgroundColor: _muted),
        );
      },
    );
  }
}

/// Tombol keluhan umum — pelanggan tinggal ketuk, tidak perlu mengetik.
class _QuickReplies extends StatelessWidget {
  const _QuickReplies({required this.enabled, required this.onSelected});

  final bool enabled;
  final void Function(String) onSelected;

  @override
  Widget build(BuildContext context) {
    return Container(
      color: Colors.white,
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 4),
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: Row(
          children: _quickReplies
              .map(
                (text) => Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: OutlinedButton(
                    onPressed: enabled ? () => onSelected(text) : null,
                    style: OutlinedButton.styleFrom(
                      side: const BorderSide(color: _indihomeRed),
                      foregroundColor: _indihomeRed,
                      padding: const EdgeInsets.symmetric(
                        horizontal: 14,
                        vertical: 8,
                      ),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(20),
                      ),
                    ),
                    child: Text(text, style: const TextStyle(fontSize: 13)),
                  ),
                ),
              )
              .toList(),
        ),
      ),
    );
  }
}

class _Composer extends StatelessWidget {
  const _Composer({
    required this.controller,
    required this.sending,
    required this.onSend,
    this.hintText = 'Tulis keluhan Anda di sini...',
  });

  final TextEditingController controller;
  final bool sending;
  final VoidCallback onSend;
  final String hintText;

  @override
  Widget build(BuildContext context) {
    return Container(
      color: Colors.white,
      padding: EdgeInsets.fromLTRB(
        16,
        6,
        16,
        10 + MediaQuery.of(context).padding.bottom,
      ),
      child: Row(
        children: [
          Expanded(
            child: TextField(
              controller: controller,
              enabled: !sending,
              textInputAction: TextInputAction.send,
              onSubmitted: (_) => onSend(),
              decoration: InputDecoration(
                hintText: hintText,
                hintStyle: const TextStyle(color: _muted),
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 12,
                ),
                filled: true,
                fillColor: _surface,
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(24),
                  borderSide: BorderSide.none,
                ),
              ),
            ),
          ),
          const SizedBox(width: 10),
          SizedBox(
            width: 48,
            height: 48,
            child: FilledButton(
              onPressed: sending ? null : onSend,
              style: FilledButton.styleFrom(
                backgroundColor: _indihomeRed,
                padding: EdgeInsets.zero,
                shape: const CircleBorder(),
              ),
              child: sending
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(
                        strokeWidth: 2.5,
                        color: Colors.white,
                      ),
                    )
                  : const Icon(Icons.send, size: 20),
            ),
          ),
        ],
      ),
    );
  }
}
