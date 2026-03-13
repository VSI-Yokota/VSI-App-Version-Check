# coding: utf-8

import re
from checkers.abstract import AbstractVersionCheck
from datetime import datetime, timezone
from typing import Optional, Iterable, List
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class TeraTermVersionCheck(AbstractVersionCheck):

    def __init__(self, target_date, url):
        super().__init__(target_date, url)
        self.label = "TeraTerm" + self.separator
        self.url = url

    def _parse_iso8601_utc_naive(self, s: str) -> Optional[datetime]:
        """
        GitHub の relative-time の datetime 属性（例: '2025-09-16T13:12:36Z'）を
        Python の naive datetime (UTC) に変換。
        """
        if not s:
            return None
        try:
            # 'Z' を UTC として扱い、最終的に naive(UTC) に落とす
            if s.endswith("Z"):
                dt = datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")
                return dt  # UTC naive として扱う（他処理と整合）
            else:
                # +00:00 等のオフセットが付く場合に備えたフォールバック
                # Python 3.11 以降なら fromisoformat で OK
                dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
                # aware → naive(UTC) へ
                if dt.tzinfo:
                    dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
                return dt
        except Exception:
            return None

    def _find_first_date_in_dom_order(self, root) -> Optional[datetime]:
        """
        DOM 先頭の <relative-time datetime="..."> の値を返す（見つからなければ None）。
        """
        try:
            first = root.find_element(By.CSS_SELECTOR, "relative-time[datetime]")
        except Exception:
            return None
        iso = first.get_attribute("datetime") or ""
        return self._parse_iso8601_utc_naive(iso)

    def _collect_all_datetimes(self, root) -> List[datetime]:
        """
        ページ内の <relative-time datetime="..."> をすべて集めて datetime 化。
        """
        dts: List[datetime] = []
        for el in root.find_elements(By.CSS_SELECTOR, "relative-time[datetime]"):
            iso = el.get_attribute("datetime") or ""
            dt = self._parse_iso8601_utc_naive(iso)
            if dt:
                dts.append(dt)
        return dts

    def get_update_date(self):

        try:
            self.logger.info(f"Accessing URL: {self.url}")
            driver = self._new_driver()
            driver.get(self.url)

            # relative-time 要素の出現を待機
            wait = WebDriverWait(driver, 10)
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "relative-time[datetime]")))

            root = driver  # ページ全体から拾えば十分だが、範囲を絞るなら .Box-body でもOK

            # ① 先頭行（最上段）の日付を優先
            first_dt = self._find_first_date_in_dom_order(root)
            if first_dt:
                return first_dt

            # ② フォールバック：すべて集めて最大（最新）を返す
            candidates = self._collect_all_datetimes(root)
            if not candidates:
                raise RuntimeError("GitHubのTagsページから <relative-time datetime> が見つかりませんでした。")

            return max(candidates)
        except Exception as e:
            self.logger.error(self.label + "error occured")
