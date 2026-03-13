# coding: utf-8

import re
from checkers.abstract import AbstractVersionCheck
from datetime import datetime
from typing import Optional, Iterable
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class VeraCryptVersionCheck(AbstractVersionCheck):

    # クラス定数：'(Month Day(th), Year):' にマッチ（末尾コロンは任意）
    _DATE_PAT = re.compile(
        r"\((?:January|February|March|April|May|June|July|August|September|October|November|December)"
        r"\s+\d{1,2}(?:st|nd|rd|th)?\s*,\s*\d{4}\)\s*:?",
        flags=re.IGNORECASE
    )

    def __init__(self, target_date, url):
        super().__init__(target_date, url)
        self.label = "VeraCrypt" + self.separator
        self.url = url

    def _normalize_date_str(self, s: str) -> str:
        """
        '(September 20th, 2025):' のような文字列から
        括弧・末尾コロン・序数接尾辞を取り除き 'September 20, 2025' を返す。
        """
        s = s.strip()
        # 先頭 '(' と 末尾 '):' または ')' を除去
        if s.startswith("("):
            s = s[1:]
        s = s[:-1] if s.endswith(")") else s
        s = s[:-2] if s.endswith(":") else s
        # 序数接尾辞を削除（20th -> 20 など）
        s = re.sub(r"\b(\d{1,2})(st|nd|rd|th)\b", r"\1", s, flags=re.IGNORECASE)
        # 余分な空白正規化
        s = re.sub(r"\s+", " ", s).strip()
        return s

    def _try_parse_en_date(self, d: str) -> Optional[datetime]:
        """
        英語の月名を含む 'September 20, 2025' などを datetime に。
        フル月名・省略月名の両方を試す。
        """
        for fmt in ("%B %d, %Y", "%b %d, %Y"):
            try:
                return datetime.strptime(d, fmt)
            except ValueError:
                continue
        return None

    def _extract_date_candidates(self, texts: Iterable[str]) -> list[datetime]:
        """
        一連のテキストから '(Month Day(th), Year):' パターンを拾って datetime 化。
        """
        results: list[datetime] = []
        for t in texts:
            for m in self._DATE_PAT.finditer(t):
                raw = m.group(0)
                norm = self._normalize_date_str(raw)
                dt = self._try_parse_en_date(norm)
                if dt:
                    results.append(dt)
        return results

    def _find_first_date_in_dom_order(self, root) -> Optional[datetime]:
        """
        DOM の上から順に (p, h1–h6, li) を走査し、最初に見つかった日付を返す。
        見つからなければ None。
        """
        # CSS の複合セレクタは DOM 順で返される
        selectors = "p, h1, h2, h3, h4, h5, h6, li"
        for el in root.find_elements(By.CSS_SELECTOR, selectors):
            # innerText で <sup>th</sup> などを含む実テキストを取得
            txt = el.get_attribute("innerText") or ""
            txt = txt.strip()
            if not txt:
                continue
            m = self._DATE_PAT.search(txt)
            if m:
                norm = self._normalize_date_str(m.group(0))
                dt = self._try_parse_en_date(norm)
                if dt:
                    return dt
        return None

    def get_update_date(self):
        driver = None
        try:
            self.logger.info(f"Accessing URL: {self.url}")
            driver = self._new_driver()
            driver.get(self.url)
            timeout_sec = 10

            wait = WebDriverWait(driver, timeout_sec)
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".wikidoc")))

            root = driver.find_element(By.CSS_SELECTOR, ".wikidoc")

            # ① まずは「最上位（最初）の要素」の日付を優先して返す
            first_dt = self._find_first_date_in_dom_order(root)
            if first_dt:
                return first_dt

            # ② フォールバック：全候補から最新（最大）を返す
            texts: list[str] = []
            for sel in ["p", "h1,h2,h3,h4,h5,h6", "li"]:
                for el in root.find_elements(By.CSS_SELECTOR, sel):
                    txt = el.text.strip()
                    if txt:
                        texts.append(txt)

            candidates = self._extract_date_candidates(texts)

            if not candidates:
                # 念のためページ全体テキストでも再検索
                all_text = root.text
                candidates = self._extract_date_candidates([all_text])

            if not candidates:
                raise RuntimeError("リリース日付の形式 '(Month Day(th), Year):' が見つかりませんでした。")

            # 一番新しい日付
            return max(candidates)

        except Exception as e:
            self.logger.error(e)
        finally:
            # driver が未生成でなければ終了
            if 'driver' in locals():
                driver.quit()
