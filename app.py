"""
QA System – Rumah Sakit Sehat Selalu
FastAPI backend + OpenSearch search & rule-based QA engine (v2)
"""

from __future__ import annotations

import json as _json
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, Response
from opensearchpy import OpenSearch


# ── Custom UTF-8 JSON response ────────────────────────────────────────────────

class J(Response):
    media_type = "application/json; charset=utf-8"
    def __init__(self, content, **kw):
        super().__init__(content=_json.dumps(content, ensure_ascii=False, default=str), **kw)


app = FastAPI(title="RS Sehat Selalu – QA System", version="2.0.0", default_response_class=J)

ES = OpenSearch(
    hosts=[{"host": "localhost", "port": 9200}],
    http_auth=("admin", "admin"),
    use_ssl=False,
    verify_certs=False,
)

TEMPLATES = Path(__file__).parent / "templates"


# ── helpers ───────────────────────────────────────────────────────────────────

def _search(index: str, body: dict, size: int = 20) -> list[dict]:
    resp = ES.search(index=index, body=body, size=size)
    return [h["_source"] for h in resp["hits"]["hits"]]


def fmt_idr(amount) -> str:
    return "Rp {:,.0f}".format(int(amount or 0)).replace(",", ".")


# ── REST endpoints ────────────────────────────────────────────────────────────

@app.get("/api/departemen")
def get_departemen():
    return _search("rs_departemen", {"query": {"match_all": {}}})


@app.get("/api/dokter")
def get_dokter():
    return _search("rs_dokter", {"query": {"match_all": {}}, "sort": [{"id_dokter": "asc"}]})


@app.get("/api/tim")
def get_tim():
    return _search("rs_tim_medis", {"query": {"match_all": {}}})


@app.get("/api/pasien")
def get_pasien():
    return _search("rs_pasien", {"query": {"match_all": {}}, "sort": [{"id_pasien": "asc"}]})


@app.get("/api/operasi")
def get_operasi():
    """Operasi + tagihan di-join di Python (id_tagihan FK)."""
    ops = _search("rs_operasi", {"query": {"match_all": {}}, "sort": [{"id_operasi": "asc"}]})
    tagihans = {
        t["id_operasi"]: t
        for t in _search("rs_tagihan", {"query": {"match_all": {}}})
    }
    for op in ops:
        op["tagihan"] = tagihans.get(op["id_operasi"])
    return ops


@app.get("/api/tagihan")
def get_tagihan():
    """Index rs_tagihan mandiri."""
    return _search("rs_tagihan", {"query": {"match_all": {}}, "sort": [{"id_tagihan": "asc"}]})


@app.get("/api/search")
def global_search(q: str = Query(..., min_length=1)):
    indices = {
        "rs_dokter": "Dokter", "rs_pasien": "Pasien",
        "rs_tim_medis": "Tim Medis", "rs_operasi": "Operasi",
        "rs_tagihan": "Tagihan", "rs_knowledge": "Knowledge Base",
        "rs_departemen": "Departemen",
    }
    results: list[dict] = []
    for idx, label in indices.items():
        try:
            resp = ES.search(
                index=idx,
                body={"query": {"multi_match": {"query": q, "fields": ["*"], "fuzziness": "AUTO"}}},
                size=4,
            )
            for h in resp["hits"]["hits"]:
                if h["_score"] > 0.1:
                    results.append({"index": idx, "label": label, "score": h["_score"], "source": h["_source"]})
        except Exception:
            pass
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:20]


# ── QA Engine ─────────────────────────────────────────────────────────────────

def _match(text: str, *patterns: str) -> bool:
    t = text.lower()
    return any(re.search(p, t) for p in patterns)


def _kb(q: str) -> str | None:
    resp = ES.search(
        index="rs_knowledge",
        body={"query": {"multi_match": {"query": q, "fields": ["judul^2", "konten", "tags"], "fuzziness": "AUTO"}}},
        size=1,
    )
    hits = resp["hits"]["hits"]
    if hits and hits[0]["_score"] > 0.3:
        s = hits[0]["_source"]
        return f"**{s['judul']}**\n\n{s['konten']}"
    return None


def _all_tagihan() -> list[dict]:
    return _search("rs_tagihan", {"query": {"match_all": {}}, "sort": [{"id_tagihan": "asc"}]})


def _tagihan_by_patient(name: str) -> dict | None:
    results = _search("rs_tagihan", {"query": {"match": {"nama_pasien": name}}})
    return results[0] if results else None


def answer_question(question: str) -> dict[str, Any]:
    q  = question.strip()
    ql = q.lower()

    # ── 1. Profil RS ──────────────────────────────────────────────────────────
    if _match(ql, r"rumah sakit", r"sehat selalu", r"profil rs", r"tentang rs"):
        return {"answer": _kb(q) or "RS Sehat Selalu memiliki 2 departemen: Kardiologi dan Neurologi.", "data": None, "source": "knowledge_base"}

    # ── 2. Departemen ─────────────────────────────────────────────────────────
    if _match(ql, r"departemen", r"spesiali[st]", r"divisi") and not _match(ql, r"dokter|tim|pasien|operasi|tagihan|bayar"):
        depts = _search("rs_departemen", {"query": {"match_all": {}}})
        if _match(ql, r"kardiolog|jantung"):
            d = next((x for x in depts if x["nama_dept"] == "Kardiologi"), None)
            return {"answer": f"**Departemen Kardiologi**\n\n{d['keterangan']}", "data": None, "source": "opensearch:rs_departemen"}
        if _match(ql, r"neurolog|saraf"):
            d = next((x for x in depts if x["nama_dept"] == "Neurologi"), None)
            return {"answer": f"**Departemen Neurologi**\n\n{d['keterangan']}", "data": None, "source": "opensearch:rs_departemen"}
        rows = [{"Nama": d["nama_dept"], "Spesialisasi": d["spesialisasi"], "Keterangan": d["keterangan"]} for d in depts]
        return {"answer": f"RS Sehat Selalu memiliki **{len(depts)} departemen spesialis**:", "data": rows, "source": "opensearch:rs_departemen"}

    # ── 3. Dokter ─────────────────────────────────────────────────────────────
    if _match(ql, r"dokter|dr\.|tenaga medis") and not _match(ql, r"tagihan|operasi|bayar"):
        for name in ["budi", "badu", "bagas", "benny", "beduh", "berta", "bastian"]:
            if name in ql:
                docs = _search("rs_dokter", {"query": {"match": {"nama_dokter": name}}})
                if docs:
                    d = docs[0]
                    return {
                        "answer": f"**{d['nama_dokter']}** – spesialis **{d['spesialisasi']}** di Departemen **{d['departemen']}**.\nTim: {', '.join(d.get('tim_medis', []))}",
                        "data": None, "source": "opensearch:rs_dokter",
                    }
        if _match(ql, r"kardiolog|jantung"):
            docs = _search("rs_dokter", {"query": {"term": {"departemen": "Kardiologi"}}})
            rows = [{"ID": d["id_dokter"], "Nama": d["nama_dokter"], "Tim": ", ".join(d.get("tim_medis", []))} for d in docs]
            return {"answer": f"**{len(docs)} dokter** di Departemen Kardiologi:", "data": rows, "source": "opensearch:rs_dokter"}
        if _match(ql, r"neurolog|saraf"):
            docs = _search("rs_dokter", {"query": {"term": {"departemen": "Neurologi"}}})
            rows = [{"ID": d["id_dokter"], "Nama": d["nama_dokter"], "Tim": ", ".join(d.get("tim_medis", []))} for d in docs]
            return {"answer": f"**{len(docs)} dokter** di Departemen Neurologi:", "data": rows, "source": "opensearch:rs_dokter"}
        docs = _search("rs_dokter", {"query": {"match_all": {}}, "sort": [{"id_dokter": "asc"}]})
        rows = [{"ID": d["id_dokter"], "Nama": d["nama_dokter"], "Dept": d["departemen"], "Tim": ", ".join(d.get("tim_medis", []))} for d in docs]
        return {"answer": f"RS Sehat Selalu memiliki **{len(docs)} dokter**:", "data": rows, "source": "opensearch:rs_dokter"}

    # ── 4. Tim Medis ──────────────────────────────────────────────────────────
    if _match(ql, r"tim gercep|tim medis|tim operasi|anggota tim"):
        if _match(ql, r"tim gercep|anggota"):
            tims = _search("rs_tim_medis", {"query": {"match": {"nama_tim": "Tim Gercep"}}})
        else:
            tims = _search("rs_tim_medis", {"query": {"match_all": {}}})
        if tims:
            t = tims[0]
            anggota = t.get("anggota_tim", [])
            rows = [{"Nama": a["nama_dokter"], "Departemen": a["departemen"]} for a in anggota]
            return {
                "answer": f"**{t['nama_tim']}** – {t['keterangan']}\n\nAnggota ({len(anggota)} dokter):",
                "data": rows, "source": "opensearch:rs_tim_medis",
            }

    # ── 5. Tagihan / Pembayaran / Asuransi / Konfirmasi ──────────────────────
    if _match(ql, r"tagihan|bayar|biaya|pembayaran|asuransi|polis|cover|lunas|bukti|konfirmasi"):
        tagihans = _all_tagihan()

        # cari per pasien
        for name in ["santoso", "ratna", "hendra", "sari", "firmansyah"]:
            if name in ql:
                t = _tagihan_by_patient(name)
                if t:
                    items = t.get("item_layanan", [])
                    rows = [{"Item": i["nama_item"], "Kategori": i["kategori"], "Biaya": fmt_idr(i["biaya"]), "Cover Asuransi": "Ya" if i["di_cover_asuransi"] else "Tidak"} for i in items]
                    konfirm = t.get("status_konfirmasi_asuransi") or "Tidak Ada"
                    ans = (
                        f"**Tagihan #{t['id_tagihan']} – {t['nama_pasien']}**\n\n"
                        f"- Diagnosa: {t.get('diagnosa', '-')}\n"
                        f"- Total Biaya: **{fmt_idr(t['total_biaya'])}**\n"
                        f"- Di-cover Asuransi: {fmt_idr(t['total_cover_asuransi'])}\n"
                        f"- Sisa Bayar Mandiri: {fmt_idr(t['sisa_bayar_mandiri'])}\n"
                        f"- Tipe Pembayaran: {t['tipe_pembayaran']}\n"
                        f"- Metode: {t['metode_pembayaran']}\n"
                        f"- Status: **{t['status_bayar']}**\n"
                        f"- Konfirmasi Asuransi: {konfirm}\n"
                        f"- Tanggal: {t['tanggal_tagihan']}\n"
                    )
                    if "bukti_bayar" in t and t["bukti_bayar"]:
                        b = t["bukti_bayar"]
                        ans += f"- No. Bukti: {b['no_bukti']} ({b['tanggal_bayar']})\n"
                    return {"answer": ans, "data": rows, "source": "opensearch:rs_tagihan"}

        # belum lunas
        if _match(ql, r"belum lunas|belum bayar|tunggakan"):
            rows = [{"Pasien": t["nama_pasien"], "Total": fmt_idr(t["total_biaya"]), "Metode": t["metode_pembayaran"], "Status": t["status_bayar"]}
                    for t in tagihans if t["status_bayar"] != "Lunas"]
            if rows:
                return {"answer": f"**{len(rows)} tagihan belum lunas:**", "data": rows, "source": "opensearch:rs_tagihan"}
            return {"answer": "Semua tagihan sudah berstatus Lunas.", "data": None, "source": "opensearch:rs_tagihan"}

        # konfirmasi asuransi
        if _match(ql, r"konfirmasi"):
            rows = [{"Pasien": t["nama_pasien"], "Tipe": t["tipe_pembayaran"], "Konfirmasi": t.get("status_konfirmasi_asuransi") or "Tidak Ada"}
                    for t in tagihans]
            return {"answer": _kb(q) or "Status konfirmasi asuransi per pasien:", "data": rows, "source": "opensearch:rs_tagihan"}

        # asuransi umum
        if _match(ql, r"asuransi|polis|cover|klaim"):
            kb_ans = _kb(q)
            rows = [{"Pasien": t["nama_pasien"], "Total": fmt_idr(t["total_biaya"]),
                     "Cover Asuransi": fmt_idr(t["total_cover_asuransi"]),
                     "Sisa Mandiri": fmt_idr(t["sisa_bayar_mandiri"]), "Konfirmasi": t.get("status_konfirmasi_asuransi") or "-"}
                    for t in tagihans if t["tipe_pembayaran"] == "Asuransi"]
            return {"answer": kb_ans or f"**{len(rows)} tagihan** menggunakan asuransi:", "data": rows, "source": "opensearch:rs_tagihan"}

        # ringkasan semua tagihan
        total = sum(t["total_biaya"] for t in tagihans)
        rows = [{"ID": t["id_tagihan"], "Pasien": t["nama_pasien"], "Total": fmt_idr(t["total_biaya"]),
                 "Cover": fmt_idr(t["total_cover_asuransi"]), "Mandiri": fmt_idr(t["sisa_bayar_mandiri"]),
                 "Metode": t["metode_pembayaran"], "Status": t["status_bayar"]}
                for t in tagihans]
        return {"answer": f"Ringkasan tagihan seluruh pasien (grand total: **{fmt_idr(total)}**):", "data": rows, "source": "opensearch:rs_tagihan"}

    # ── 6. Pasien ─────────────────────────────────────────────────────────────
    if _match(ql, r"pasien|patient"):
        for name in ["santoso", "ratna", "hendra", "sari", "firmansyah"]:
            if name in ql:
                pts = _search("rs_pasien", {"query": {"match": {"nama_pasien": name}}})
                if pts:
                    p = pts[0]
                    pj  = p.get("penanggung_jawab", {})
                    ins = p.get("asuransi", {})
                    ans = (f"**{p['nama_pasien']}** (ID: {p['id_pasien']}, Kategori: {p['kategori']})\n\n"
                           f"- Penanggung Jawab: {pj.get('nama_pj','-')} ({pj.get('hubungan','-')}), {pj.get('no_telp','-')}\n"
                           f"- Tipe Pembayaran: **{p.get('tipe_pembayaran', 'Pribadi')}**\n")
                    if ins:
                        ans += f"- Asuransi: {ins['nama_asuransi']}, Polis: {ins['no_polis']}, Limit: {fmt_idr(ins['limit_cover'])}\n"
                    return {"answer": ans, "data": None, "source": "opensearch:rs_pasien"}
        pts = _search("rs_pasien", {"query": {"match_all": {}}, "sort": [{"id_pasien": "asc"}]})
        rows = [{"ID": p["id_pasien"], "Nama": p["nama_pasien"], "Kategori": p["kategori"],
                 "PJ": p.get("penanggung_jawab", {}).get("nama_pj", "-"),
                 "Asuransi": p.get("asuransi", {}).get("nama_asuransi", "Tidak ada")} for p in pts]
        return {"answer": f"**{len(pts)} pasien VIP** terdaftar:", "data": rows, "source": "opensearch:rs_pasien"}

    # ── 7. Operasi ────────────────────────────────────────────────────────────
    if _match(ql, r"operasi|bedah|tindakan|diagnosa|ruang ok"):
        ops = _search("rs_operasi", {"query": {"match_all": {}}, "sort": [{"id_operasi": "asc"}]})
        for name in ["santoso", "ratna", "hendra", "sari", "firmansyah"]:
            if name in ql:
                matched = [o for o in ops if name in o["nama_pasien"].lower()]
                if matched:
                    o = matched[0]
                    return {
                        "answer": (f"**Operasi #{o['id_operasi']} – {o['nama_pasien']}**\n\n"
                                   f"- Tanggal: {o['waktu_operasi']}\n"
                                   f"- Diagnosa: **{o['diagnosa']}**\n"
                                   f"- Ruangan: {o['ruangan']}\n"
                                   f"- Tim Medis: {o['nama_tim']}\n"),
                        "data": None, "source": "opensearch:rs_operasi",
                    }
        rows = [{"ID": o["id_operasi"], "Pasien": o["nama_pasien"], "Tanggal": o["waktu_operasi"],
                 "Diagnosa": o["diagnosa"], "Ruangan": o["ruangan"], "Tim": o["nama_tim"]} for o in ops]
        return {"answer": f"**{len(ops)} operasi darurat** tercatat:", "data": rows, "source": "opensearch:rs_operasi"}

    # ── 8. Fallback knowledge base ────────────────────────────────────────────
    kb_ans = _kb(q)
    if kb_ans:
        return {"answer": kb_ans, "data": None, "source": "knowledge_base"}

    # ── 9. Multi-index fuzzy search ───────────────────────────────────────────
    results: list[dict] = []
    for idx in ["rs_tagihan", "rs_dokter", "rs_pasien", "rs_operasi", "rs_knowledge"]:
        try:
            resp = ES.search(index=idx, body={"query": {"multi_match": {"query": q, "fields": ["*"], "fuzziness": "AUTO"}}}, size=3)
            for h in resp["hits"]["hits"]:
                if h["_score"] > 0.2:
                    results.append({"sumber": idx, "skor": round(h["_score"], 2), "data": h["_source"]})
        except Exception:
            pass
    if results:
        results.sort(key=lambda x: x["skor"], reverse=True)
        top = results[0]["data"]
        summary = top.get("konten") or top.get("keterangan") or top.get("diagnosa") or str(list(top.values())[:3])
        return {
            "answer": f"Ditemukan **{len(results)} hasil** relevan. Teratas dari **{results[0]['sumber']}**:\n\n{summary}",
            "data": [{"Sumber": r["sumber"], "Skor": r["skor"], "Info": str(list(r["data"].values())[:3])} for r in results[:5]],
            "source": "multi_index",
        }

    return {"answer": "Maaf, tidak ada informasi yang relevan. Coba tanya tentang dokter, pasien, operasi, tagihan, atau asuransi.", "data": None, "source": "not_found"}


@app.get("/api/qa")
def qa_endpoint(q: str = Query(..., min_length=1)):
    return J(content=answer_question(q))


# ── Halaman HTML ──────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def index():
    return HTMLResponse((TEMPLATES / "index.html").read_text(encoding="utf-8"))


