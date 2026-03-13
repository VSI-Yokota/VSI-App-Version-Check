# coding: utf-8

from checkers.abstract import AbstractVersionCheck
from datetime import datetime
import re

class MODXVersionCheck(AbstractVersionCheck):

    def __init__(self, target_date, url):
        super().__init__(target_date, url)
        self.label = "MODX" + self.separator
        self.url = url

    def get_update_date(self):

        try:
            # カードの更新日を取得
            cards = self.soup.find_all('div', class_='card-body')
            last_update = None

            for card in cards:
                date_text = card.find('div', class_='tags byline text-uppercase opacity-80')
                if date_text:
                    date_text = date_text.get_text()
                    date = self._extract_date_candidate(date_text)
                    if date:
                        date = datetime.strptime(date, "%B %d, %Y")
                        if not last_update or date > last_update:
                            last_update = date

            return last_update
        except Exception as e:
            self.logger.error(self.label + "error occured")


    def _extract_date_candidate(self, date_text: str) -> str | None:
        """
        一連のテキストから 'Month day, Year' パターンを拾って datetime 化。
        """
        # "Updated: "で始まる部分を探す
        if "Updated: " in date_text:
            return date_text.split("Updated: ")[-1].strip()
        else:
            month_day_year = re.compile(
                r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
                r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|"
                r"Dec(?:ember)?)\s+\d{1,2},\s+\d{4}\b"
            )
            m = month_day_year.search(date_text)
            if m:
                return m.group(0)

            # 2) フォールバック：スラッシュ区切りの末尾を採用
            parts = [p.strip() for p in date_text.split("/") if p.strip()]
            return parts[-1] if parts else None
