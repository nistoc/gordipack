#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-self-update — приёмка самостоятельности контура: знает источник и умеет обновиться.

ЗАЧЕМ. Вопрос владельца 2026-08-19 09:22 UTC: «откуда tapas берёт инструментарий? он ведь
не скачал себе независимый репозиторий, чтобы не зависеть от твоих апгрейдов и чтобы мог
сам скачивать обновления». Ответ на тот момент: НИОТКУДА. Контур получал разовую копию файлов
с рабочего каталога соседа, не хранил ни источника, ни версии, и обновиться мог только чужой
рукой — то есть был не самостоятельной командой, а придатком чужой машины.

    python <КОНТУР>/vnext-tools/bite-self-update.py

⚖️ КАРТОЧКА #667: ОБРАЗЕЦ-ВЫГРУЗКА. Приёмка собирает свой контур из образца (template_root).
Если образец — выгрузка пакета без git (архив) или репозиторий без адреса origin, источником
собранного контура ПО ПОСТРОЕНИЮ записывается каталог на этой машине: случай ③ («источник —
общий репозиторий») мерить не на чем, и он помечается «⚪ не проверено» (код 2, если провалов
нет). Остальные случаи мерятся как прежде — их краснота на таком образце есть находка, а не
нехватка данных.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import sqlite3
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402

import mezo_stand  # временный каталог убирается при успехе, сохраняется при провале

CASES = DIFFER = 0
SKIPPED: list[str] = []
NL = chr(10)
TEMPLATE = mezo_paths.template_root(__file__)
INIT = TEMPLATE / "scripts" / "init-group.py"
UPDATER = (mezo_paths.container_root(__file__) / ".mezosync" / "scripts"
           / "update-tools.py")


def shared_origin_reason() -> str | None:
    """Предпосылка случая ③, спрошенная у образца ДО сборки (карточка #667): None — у
    образца есть адрес общего репозитория (origin вида http… / git@…), и собранный из него
    контур обязан записать именно его. Иначе — причина честного «не проверено»."""
    r = subprocess.run(["git", "-C", str(TEMPLATE), "remote", "get-url", "origin"],
                       capture_output=True, text=True)
    url = (r.stdout or "").strip()
    if r.returncode == 0 and url.startswith(("http", "git@")):
        return None
    return (f"образец, из которого приёмка собирает контур ({TEMPLATE}), не несёт адреса "
            "общего репозитория — " + (f"origin у него «{url}»" if url else
                                       "это выгрузка без git или репозиторий без origin")
            + ": источник собранного контура по построению — каталог на этой машине, "
              "мерить ③ не на чем")


def case(title, ok, detail, differ=False):
    global CASES, DIFFER
    CASES += 1
    DIFFER += 1 if differ else 0
    print(("✅ " if ok else "🔴 ") + title)
    print("   " + detail)
    return ok


def case_skip(title, reason):
    """Честный отказ мерить случай: ⚪, не ✅ и не 🔴 (карточка #667)."""
    SKIPPED.append(title)
    print("⚪ " + title)
    print("   пропущен: не проверено: " + reason)


def main() -> int:
    ok = True
    origin_reason = shared_origin_reason()   # предпосылка ③ — до первого случая
    tmp = mezo_stand.new("bite-selfupd-")
    env = mezo_stand.stand_env(tmp)  # среда закреплена за стендом: MEZO_CONTAINER вызывающего сюда не доезжает (записка #5096)
    try:
        r = subprocess.run([sys.executable, str(INIT), "--name", "biteupd",
                            "--path", str(tmp / ".mezosync"), "--roles", "COORD"],
                           capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
        db = tmp / ".mezosync" / "mezosync.db"
        # 🪤 СУДИТСЯ ИСХОД ЗАПУСКА, А НЕ НАЛИЧИЕ ФАЙЛА. Первая редакция смотрела только
        # на существование базы — и объявила собранным контур, сборка которого УПАЛА
        # с ошибкой посередине: файл базы рождается на первом шаге и переживает падение
        # любого следующего. Поймано 19.08 живым падением на шаге отпечатков.
        ok &= case("① контур собрался — судится ИСХОД запуска, не наличие файла базы",
                   r.returncode == 0 and db.exists(),
                   (f"код выхода {r.returncode} · база {'есть' if db.exists() else 'НЕТ'} · "
                    + ((r.stdout or "") + (r.stderr or ""))[-160:].strip()))
        if not db.exists():
            return 1
        # Обновление берёт версию из общего репозитория, а она может быть старше испытуемой и не знать об отказе записи,
        # который поставила сборка; тогда установщик верно откажет. Здесь судится само обновление, поэтому отказ снят
        mezo_stand.strip_wall_guard(db)

        con = sqlite3.connect(db)
        meta = dict(con.execute("SELECT key, value FROM meta"))
        con.close()
        ok &= case("② контур знает, ОТКУДА и из какой версии собран",
                   bool(meta.get("template_source")) and bool(meta.get("template_commit")),
                   f"источник {meta.get('template_source', 'НЕТ')} · версия "
                   f"{meta.get('template_commit', 'НЕТ')}. До 19.08 спросить контур об этом было "
                   f"НЕЧЕМ: ответ жил только в голове того, кто собирал", differ=True)
        if origin_reason:
            case_skip("③ источник — ОБЩИЙ репозиторий, а не каталог на чьей-то машине",
                      origin_reason + f" (записано: {meta.get('template_source')})")
        else:
            ok &= case("③ источник — ОБЩИЙ репозиторий, а не каталог на чьей-то машине",
                       str(meta.get("template_source", "")).startswith(("http", "git@")),
                       f"{meta.get('template_source')} — стой здесь путь на машине соседа, контур "
                       f"зависел бы от чужого диска и не обновился бы вовсе", differ=True)

        upd = tmp / ".mezosync" / "scripts" / "update-tools.py"
        if not upd.exists():
            shutil.copy(UPDATER, upd)

        # 🪤 «ОТСТАЛ ОТ ИСТОЧНИКА» И «ПРАВЛЕН У СЕБЯ» — РАЗНЫЕ СЛУЧАИ, И ИЗОБРАЖАТЬ ИХ
        # ОДИНАКОВО НЕЛЬЗЯ. Первая редакция приёмки просто портила файл и ждала обновления —
        # но снаружи это неотличимо от своей правки, и починенный инструмент честно
        # отказывался затирать. Приёмка требовала от него ровно того, что мы запретили.
        # ⇒ Отставший = содержимое старое И отпечаток установки ЕМУ СООТВЕТСТВУЕТ
        # («мы это и клали, а источник с тех пор ушёл вперёд»).
        def make_stale(path: pathlib.Path, text: str):
            path.write_text(text, encoding="utf-8")
            c = sqlite3.connect(db)
            stamps = json.loads(dict(c.execute("SELECT key, value FROM meta"))
                                .get("template_files_sha") or "{}")
            stamps[path.name] = hashlib.sha256(
                path.read_bytes().replace(b"\r\n", b"\n").rstrip()).hexdigest()[:12]
            c.execute("INSERT INTO meta (key, value) VALUES ('template_files_sha', ?) "
                      "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                      (json.dumps(stamps, ensure_ascii=False),))
            c.commit()
            c.close()

        victim = tmp / ".mezosync" / "scripts" / "guard-utc.py"
        make_stale(victim, "# устаревшая копия" + NL)

        p = subprocess.run([sys.executable, str(upd)], capture_output=True, text=True,
                           encoding="utf-8", timeout=300, env=env)
        plan = (p.stdout or "") + (p.stderr or "")
        shown = "guard-utc.py" in plan
        # карточка #667: при провале — что сказало само обновление (строка отказа «⛔», а
        # нет её — первая строка вывода), иначе причину провала из вывода приёмки не видно
        plan_lines = [ln.strip() for ln in plan.splitlines() if ln.strip()]
        plan_says = next((ln for ln in plan_lines if ln.startswith("⛔")),
                         plan_lines[0] if plan_lines else "(пусто)")
        ok &= case("④ план показывает отставший файл и НИЧЕГО не пишет",
                   shown and "устаревшая копия" in victim.read_text(encoding="utf-8"),
                   "обновление, которое пишет раньше показа, нельзя ни отменить, ни обсудить"
                   + ("" if shown else
                      f" · код плана {p.returncode}, обновление сказало: «{plan_says[:240]}»"),
                   differ=True)

        p = subprocess.run([sys.executable, str(upd), "--apply"], capture_output=True,
                           text=True, encoding="utf-8", timeout=300, env=env)
        restored = "устаревшая копия" not in victim.read_text(encoding="utf-8")
        ok &= case("⑤ с --apply контур забирает свежее САМ, без чужой руки",
                   restored and "Забрано" in (p.stdout or ""),
                   "это и есть самостоятельность: обновление не требует того, кто контур собирал",
                   differ=True)

        # ⑥⑦⑧ НАХОДКИ СОСЕДА (контур tapas, ответ 19.08 10:46 UTC). Он отказался брать
        # инструменты, пока шапка обещает сохранность правок, а код перезаписывает.
        own_file = tmp / ".mezosync" / "scripts" / "backlog.py"
        own_before = "# МОЯ ПРАВКА, её терять нельзя" + NL + own_file.read_text(encoding="utf-8")
        own_file.write_text(own_before, encoding="utf-8")
        p = subprocess.run([sys.executable, str(upd)], capture_output=True, text=True,
                           encoding="utf-8", timeout=300, env=env)
        plan = (p.stdout or "") + (p.stderr or "")
        p2 = subprocess.run([sys.executable, str(upd), "--apply"], capture_output=True,
                            text=True, encoding="utf-8", timeout=300, env=env)
        intact = "МОЯ ПРАВКА" in own_file.read_text(encoding="utf-8")
        ok &= case("⑥ файл, ПРАВЛЕННЫЙ У СЕБЯ, не затирается — обещание шапки исполняется",
                   intact and "ПРАВЛЕН У ТЕБЯ" in plan,
                   "до 19.08 шапка это обещала, а код перезаписывал безусловно; сосед отказался "
                   "брать инструменты, пока противоречие не снято — и был прав", differ=True)

        # ⑦ ЗВЕНО ИЗ vnext/prototype: у потребителя лежит рядом со скриптами, в источнике — нет.
        link = tmp / ".mezosync" / "scripts" / "mention.py"
        if link.exists():
            make_stale(link, "# отставшее звено" + NL)
            subprocess.run([sys.executable, str(upd), "--apply"],
                           capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
            ok &= case("⑦ звено из соседнего каталога источника ТОЖЕ обновляется",
                       "отставшее звено" not in link.read_text(encoding="utf-8"),
                       "прежде обновлятор обходил только scripts/, и семь звеньев, которые "
                       "зовёт общий прогон, не обновлялись НИКОГДА — молча", differ=True)
        else:
            ok &= case("⑦ звено из соседнего каталога источника ТОЖЕ обновляется", False,
                       "звена mention.py нет в собранном контуре — проверять нечего", differ=True)

        # ⑧ КОНТРОЛЬ: без отпечатка установки различить свою правку НЕЧЕМ — и это говорится.
        con = sqlite3.connect(db)
        con.execute("DELETE FROM meta WHERE key = 'template_files_sha'")
        con.commit()
        con.close()
        victim.write_text("# правка без отпечатка" + NL, encoding="utf-8")
        p = subprocess.run([sys.executable, str(upd), "--apply"], capture_output=True,
                           text=True, encoding="utf-8", timeout=300, env=env)
        untouched = "правка без отпечатка" in victim.read_text(encoding="utf-8")
        ok &= case("⑧ КОНТРОЛЬ: без отпечатка установки файл НЕ обновляется молча",
                   untouched and "Отпечатков установки нет" in (p.stdout or ""),
                   "молчаливое обновление здесь неотличимо от затирания чужой правки; "
                   "цена названа ДО действия и требует явного согласия", differ=True)

        # ⑨ КАРТОЧКА #626: тот же опыт, что ④⑤ (файл отстал → --apply его обновляет), но
        # СОДЕРЖИМОЕ отставшего файла явно построено mezo_stand.crlf_twin (форма CRLF —
        # как у контура-потребителя после git-чекаута на Windows), а не платформенной
        # случайностью write_text. Отпечаток установки считается тем же приёмом, что и
        # make_stale() (CRLF→LF перед sha256) — форма файла не мешает его узнать своим.
        victim2 = tmp / ".mezosync" / "scripts" / "atomic-install.py"
        stale_text = "# устаревшая копия (CRLF)" + NL
        stale_bytes = mezo_stand.crlf_twin(stale_text).encode("utf-8")
        victim2.write_bytes(stale_bytes)
        con9 = sqlite3.connect(db)
        stamps9 = json.loads(dict(con9.execute("SELECT key, value FROM meta"))
                             .get("template_files_sha") or "{}")
        stamps9[victim2.name] = hashlib.sha256(
            victim2.read_bytes().replace(b"\r\n", b"\n").rstrip()).hexdigest()[:12]
        con9.execute("INSERT INTO meta (key, value) VALUES ('template_files_sha', ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                     (json.dumps(stamps9, ensure_ascii=False),))
        con9.commit()
        con9.close()
        p9 = subprocess.run([sys.executable, str(upd), "--apply"], capture_output=True,
                            text=True, encoding="utf-8", timeout=300, env=env)
        fixture_is_crlf = b"\r\n" in stale_bytes
        restored9 = "устаревшая копия" not in victim2.read_text(encoding="utf-8")
        ok &= case("⑨ тот же опыт (④⑤): отставший файл явно в форме CRLF — --apply "
                   "обновляет его тоже",
                   fixture_is_crlf and restored9 and "Забрано" in (p9.stdout or ""),
                   f"фикстура явно в форме CRLF: {fixture_is_crlf} · заменена после --apply: "
                   f"{restored9}", differ=True)
    finally:
        mezo_stand.release(tmp)  # уборка отложена до исхода прогона

    print()
    if not ok:
        print(f"🔴 НЕ ПРИНЯТО — случаев {CASES}, различающих {DIFFER}"
              + (f" · не проверено {len(SKIPPED)}: {' · '.join(SKIPPED)}" if SKIPPED else ""))
        return 1
    if SKIPPED:
        # ⚖️ Три исхода, не два (карточка #667): непроверенное — не провал и не «всё чисто».
        # слово «ПРИНЯТО» — договор с bite-all.py: без него общий прогон читает код 2 как отказ мерить
        print(f"⚪ САМОСТОЯТЕЛЬНОСТЬ КОНТУРА — ПРИНЯТО, не проверено {len(SKIPPED)} из "
              f"{CASES + len(SKIPPED)} (проверенных {CASES} — провалов нет): "
              + " · ".join(SKIPPED))
        # Пропуск при принятом вердикте — не отказ мерить: стенды убираются (карточка #729).
        # Через getattr: часть приёмок берёт mezo_stand из УСТАНОВЛЕННОГО каталога контура
        # (mezo_paths.live_scripts), и до установки он там прежний — прямой вызов ронял
        # приёмку на AttributeError (поймано прогоном 13.11). Прежний помощник сохранит
        # стенд по-старому, и об этом сказано СТРОКОЙ, а не молчанием.
        declare_skips = getattr(mezo_stand, "accepted_with_skips", None)
        if declare_skips is None:
            print("⚠️ mezo_stand испытуемого каталога старше этой приёмки: объявления "
                  "о пропуске в нём нет — стенды останутся как при отказе мерить "
                  "(карточка #729)")
        else:
            declare_skips()
        return 2
    print(f"✅ САМОСТОЯТЕЛЬНОСТЬ КОНТУРА — ПРИНЯТО — случаев {CASES}, различающих {DIFFER}")
    return 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
