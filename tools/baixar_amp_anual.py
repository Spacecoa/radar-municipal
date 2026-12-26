"""Baixa edições da AMP para um recorte de datas, com cache resumível.

Uso:
    python tools/baixar_amp_anual.py --inicio 2025-12-18 --fim 2026-12-17 \
        --cache /caminho/radar-municipal/dados/cache-amp

Uma edição da AMP serve a todos os municípios — o PDF é baixado uma única
vez por dia. Dias sem edição (fds/feriados) são marcados e não reconsultados.
Nenhum dado é inventado para completar falhas: erros ficam para a próxima
execução.
"""
import argparse
import hashlib
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

from radar.fontes import FonteAgregadorPR

PAUSA = 0.4  # segundos entre dias — respeito ao servidor público


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inicio", required=True)
    ap.add_argument("--fim", required=True)
    ap.add_argument("--cache", type=Path, required=True)
    args = ap.parse_args()
    inicio = date.fromisoformat(args.inicio)
    fim = date.fromisoformat(args.fim)
    args.cache.mkdir(parents=True, exist_ok=True)

    fonte = FonteAgregadorPR()
    cliente = httpx.Client(headers={"User-Agent": fonte.UA}, timeout=90)
    baixadas = sem_edicao = falhas = puladas = 0
    try:
        data = inicio
        while data <= fim:
            iso = data.isoformat()
            meta_path = args.cache / f"{iso}.json"
            pdf_path = args.cache / f"{iso}.pdf"
            if meta_path.exists() and (not meta_path.stat().st_size or pdf_path.exists()
                                       or json.loads(meta_path.read_text()).get("sem_edicao")):
                puladas += 1
                data += timedelta(days=1)
                continue
            try:
                ed = fonte._edicao_do_dia(data, cliente)
            except Exception as e:
                # token/sessão expirada: renova o cliente e tenta uma vez
                cliente.close()
                cliente = httpx.Client(headers={"User-Agent": fonte.UA}, timeout=90)
                try:
                    ed = fonte._edicao_do_dia(data, cliente)
                except Exception as e2:
                    falhas += 1
                    print(f"FALHA {iso}: {type(e2).__name__}: {e2}", flush=True)
                    data += timedelta(days=1)
                    time.sleep(PAUSA)
                    continue
            if not ed:
                meta_path.write_text(json.dumps({"data": iso, "sem_edicao": True}))
                sem_edicao += 1
            else:
                try:
                    r = cliente.get(ed["url"], timeout=180, follow_redirects=True)
                    r.raise_for_status()
                except Exception as e:
                    falhas += 1
                    print(f"FALHA PDF {iso}: {type(e).__name__}: {e}", flush=True)
                    data += timedelta(days=1)
                    time.sleep(PAUSA)
                    continue
                # Verificação pós-escrita: mounts de rede podem corromper
                # arquivos grandes; relê e confere o hash antes de seguir.
                sha = hashlib.sha256(r.content).hexdigest()
                integro = False
                for tentativa in range(3):
                    pdf_path.write_bytes(r.content)
                    try:
                        if hashlib.sha256(pdf_path.read_bytes()).hexdigest() == sha:
                            integro = True
                            break
                    except OSError:
                        pass
                    print(f"reescrevendo {iso} (leitura divergente, "
                          f"tentativa {tentativa + 1})", flush=True)
                if not integro:
                    pdf_path.unlink(missing_ok=True)
                    falhas += 1
                    print(f"FALHA GRAVACAO {iso}: disco não reteve o arquivo",
                          flush=True)
                    data += timedelta(days=1)
                    time.sleep(PAUSA)
                    continue
                meta = {"data": iso, "url": ed["url"],
                        "numero_edicao": ed.get("numero_edicao"),
                        "sha256_pdf": sha,
                        "bytes": len(r.content)}
                meta_path.write_text(json.dumps(meta, ensure_ascii=False))
                baixadas += 1
                if baixadas % 20 == 0:
                    print(f"... {iso}: {baixadas} edições baixadas", flush=True)
            data += timedelta(days=1)
            time.sleep(PAUSA)
    finally:
        cliente.close()
    print(f"FIM: {baixadas} baixadas, {sem_edicao} sem edição, "
          f"{puladas} já em cache, {falhas} falhas")


if __name__ == "__main__":
    main()
