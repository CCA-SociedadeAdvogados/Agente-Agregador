from __future__ import annotations

import re
from typing import Any, Dict, List
from uuid import uuid4

import openpyxl


def normalize_sheet_to_family(sheet: str) -> str:
    """
    Stable slugs used by the API.
    """
    mapping = {
        "Contratos Prestação de Serviços": "prestacao_servicos",
        "Contrato de Outsourcing": "outsourcing",
        "Licenciamento SW On-prem": "licenciamento_on_prem",
        "Contratos Licenciamento Saas": "licenciamento_saas",
        "Contratos com Resellers": "resellers",
        "AI": "ai",
    }
    return mapping.get(sheet, re.sub(r"\W+", "_", sheet.lower()).strip("_"))


def _clean_header(h: Any) -> str | None:
    if h is None:
        return None
    s = str(h)
    # normalize NBSP and trim
    s = s.replace("\u00a0", " ").strip()
    # collapse whitespace
    s = re.sub(r"\s+", " ", s)
    return s if s else None


def clean_text(x: Any) -> str | None:
    if x is None:
        return None
    if isinstance(x, str):
        s = x.replace("\r\n", "\n").replace("\r", "\n")
        s = "\n".join([line.rstrip() for line in s.split("\n")])
        s = re.sub(r"\n{4,}", "\n\n\n", s)
        s = s.strip()
        return s if s else None
    s = str(x).strip()
    return s if s else None


def parse_playbook_excel(path: str) -> List[Dict[str, Any]]:
    """
    Parses the provided Playbook Excel.
    Handles:
      - a description row before headers
      - headers with trailing spaces
      - pt-PT diacritics + non-breaking spaces
    """
    wb = openpyxl.load_workbook(path, data_only=True)
    out: List[Dict[str, Any]] = []

    for sheet in wb.sheetnames:
        if sheet == "Instruções":
            continue
        ws = wb[sheet]

        # Find header row (first column == "Cláusula")
        header_row = None
        for r in range(1, ws.max_row + 1):
            v = ws.cell(r, 1).value
            if isinstance(v, str) and v.replace("\u00a0", " ").strip().lower() in {"cláusula", "clausula"}:
                header_row = r
                break
        if not header_row:
            continue

        headers_raw = [ws.cell(header_row, c).value for c in range(1, ws.max_column + 1)]
        headers = [_clean_header(h) for h in headers_raw]
        # Trim trailing empty headers
        while headers and headers[-1] is None:
            headers.pop()
        ncol = len(headers)

        family = normalize_sheet_to_family(sheet)

        for r in range(header_row + 1, ws.max_row + 1):
            vals = [ws.cell(r, c).value for c in range(1, ncol + 1)]
            if all(v is None or str(v).strip() == "" for v in vals):
                continue
            if vals[0] is None:
                continue

            row = dict(zip(headers, vals))

            clause_name = clean_text(row.get("Cláusula") or row.get("Clausula"))
            if not clause_name:
                continue

            # Common field name variants (defensive)
            importance = clean_text(row.get("Importância da Cláusula") or row.get("Importancia da Cláusula") or row.get("Importância da Cláusula "))
            company_position = clean_text(
                row.get("Posição da empresa e justificação [interna] para a cláusula padrão da empresa")
                or row.get("Posição da empresa e justificação [interna] para a cláusula padrão da empresa ")
            )

            if family != "ai":
                item = {
                    "id": str(uuid4()),
                    "contract_family": family,
                    "sheet_name": sheet,
                    "clause_name": clause_name,
                    "importance": importance,
                    "company_position": company_position,
                    "standard_clause": clean_text(row.get("Cláusula padrão da empresa") or row.get("Cláusula padrão da empresa ")),
                    "fallback_clause": clean_text(row.get("Solução alternativa aceitável (Fall-back)") or row.get("Solução alternativa aceitável")),
                    "discussion_points": clean_text(row.get("Principais pontos de discussão entre as Partes")),
                    "negotiation_points": clean_text(row.get("Pontos a colocar na negociaçao da Cláusula") or row.get("Pontos a colocar na negociaçao da  Cláusula ")),
                    "redflags": clean_text(row.get("Posições inaceitáveis (REDFLAG)")),
                    "high_risk_clause": None,
                    "base_clause": None,
                }
            else:
                item = {
                    "id": str(uuid4()),
                    "contract_family": family,
                    "sheet_name": sheet,
                    "clause_name": clause_name,
                    "importance": importance,
                    "company_position": None,
                    "standard_clause": None,
                    "fallback_clause": None,
                    "discussion_points": None,
                    "negotiation_points": None,
                    "redflags": None,
                    "high_risk_clause": clean_text(row.get("Sistemas de Risco Elevado")),
                    "base_clause": clean_text(row.get("Cláusula Base") or row.get("Cláusula Base ")),
                }

            out.append(item)

    return out
