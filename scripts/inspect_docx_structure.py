import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path


NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def para_text(para):
    return "".join(t.text or "" for t in para.findall(".//w:t", NS)).strip()


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python scripts/inspect_docx_structure.py <file.docx>")
        return 1

    path = Path(sys.argv[1])
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read("word/document.xml"))
        body = root.find("w:body", NS)
        for child in body:
            tag = child.tag.split("}")[-1]
            if tag == "p":
                style = child.find("w:pPr/w:pStyle", NS)
                style_name = style.get(f"{W_NS}val") if style is not None else ""
                print(f"P|{style_name}|{para_text(child)}")
            elif tag == "tbl":
                print("TBL")
                for tr in child.findall("w:tr", NS):
                    cells = []
                    for tc in tr.findall("w:tc", NS):
                        cell_paras = [para_text(p) for p in tc.findall(".//w:p", NS)]
                        cells.append(" / ".join(filter(None, cell_paras)))
                    print("ROW|" + " || ".join(cells))
                print("ENDTBL")
            else:
                print(tag)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
