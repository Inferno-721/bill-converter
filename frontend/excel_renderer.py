"""
Excel renderer: fills extracted invoice data into the Excel template.
"""
import os
import shutil
import logging

import openpyxl

logger = logging.getLogger("ExcelRenderer")

# Resolve project root (two levels up from this file)
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_TEMPLATE = os.path.join(PROJECT_ROOT, "data", "templates", "invoice_template.xlsx")


def _find_cell(ws, keywords, max_row=30):
    """Search for the first cell whose value contains any of the keywords."""
    for row in ws.iter_rows(max_row=max_row):
        for cell in row:
            if cell.value:
                val = str(cell.value).lower()
                for k in keywords:
                    if k.lower() in val:
                        return cell
    return None


def _clear_rows(ws, start_row, cols, count=20):
    for r in range(start_row, start_row + count):
        for c in cols:
            ws.cell(row=r, column=c, value=None)


def _write_next_to(ws, cell, value):
    """Write value to the next meaningful cell after a label."""
    target = cell.column + 2  # skip merged/separator cells
    existing = ws.cell(row=cell.row, column=target).value
    if existing is None:
        alt = cell.column + 1
        if ws.cell(row=cell.row, column=alt).value is not None:
            target = alt
    ws.cell(row=cell.row, column=target, value=value)
    return target


def render_excel(data, output_file, template_file=None):
    """Copy the Excel template and fill it with extracted invoice data."""
    template = template_file or DEFAULT_TEMPLATE
    if not os.path.exists(template):
        raise FileNotFoundError(f"Template not found: {template}")

    shutil.copy(template, output_file)
    wb = openpyxl.load_workbook(output_file)
    ws = wb.active

    # --- Invoice Number ---
    cell = _find_cell(ws, ["invoice no", "inv no"], max_row=15)
    if cell:
        col = _write_next_to(ws, cell, data.invoice_meta.invoice_number)
        logger.info(f"Wrote Invoice No at R{cell.row}C{col}")

    # --- Date ---
    cell = _find_cell(ws, ["invoice date", "date"], max_row=15)
    if cell:
        col = _write_next_to(ws, cell, str(data.invoice_meta.invoice_date))
        logger.info(f"Wrote Date at R{cell.row}C{col}")

    # --- Customer ---
    cell = _find_cell(ws, ["customer", "bill to", "party name"], max_row=15)
    if cell:
        target = cell.column + 1
        val = str(ws.cell(row=cell.row, column=target).value or "")
        if not val or val.strip() == ":":
            target += 1
        ws.cell(row=cell.row, column=target, value=data.customer.name)
        logger.info(f"Wrote Customer at R{cell.row}C{target}")

    # --- Items Table ---
    header = _find_cell(ws, ["item", "product", "description", "particulars"], max_row=25)
    if header:
        # Map columns by reading header row
        col_map = {}
        for c in ws[header.row]:
            v = str(c.value).lower() if c.value else ""
            if "item" in v or "product" in v or "description" in v:
                col_map["name"] = c.column
            elif "hsn" in v or "batch" in v:
                col_map["hsn"] = c.column
            elif "qty" in v or "quantity" in v:
                col_map["qty"] = c.column
            elif "rate" in v or "price" in v:
                col_map["rate"] = c.column
            elif "amount" in v or "total" in v:
                col_map["amount"] = c.column

        if col_map:
            _clear_rows(ws, header.row + 1, list(col_map.values()))
            for i, item in enumerate(data.items):
                r = header.row + 1 + i
                if "name" in col_map:
                    ws.cell(row=r, column=col_map["name"], value=item.part_name)
                if "hsn" in col_map:
                    ws.cell(row=r, column=col_map["hsn"], value=item.hsn_code or item.batch_no)
                if "qty" in col_map:
                    ws.cell(row=r, column=col_map["qty"], value=item.qty)
                if "rate" in col_map:
                    ws.cell(row=r, column=col_map["rate"], value=item.rate)
                if "amount" in col_map:
                    ws.cell(row=r, column=col_map["amount"], value=item.amount)
            logger.info(f"Wrote {len(data.items)} items starting at row {header.row + 1}")

    # --- Totals ---
    for r in range(20, 50):
        for c in range(1, 15):
            cell = ws.cell(row=r, column=c)
            if cell.value and "total" in str(cell.value).lower():
                target = cell.column + 1
                val = str(ws.cell(row=cell.row, column=target).value or "")
                if not val or val.strip() == ":":
                    target += 1
                ws.cell(row=cell.row, column=target, value=data.totals.invoice_total)
                logger.info(f"Wrote Total at R{cell.row}C{target}")
                break
        else:
            continue
        break

    wb.save(output_file)
    logger.info(f"Saved Excel: {output_file}")
