# coding: utf-8

import re
from checkers.abstract import AbstractVersionCheck
from datetime import datetime
from typing import Optional, Tuple
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class QnapTS464VersionCheck(AbstractVersionCheck):

    def __init__(self, target_date, url):
        super().__init__(target_date, url)
        self.label = "Qnap TS-464" + self.separator
        self.url = url

    def get_update_date(self):

        try:
            self.logger.info(f"Accessing URL: {self.url}")
            chrome_options = Options()
            chrome_options.add_argument("--headless=new")
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--lang=ja-JP")
            chrome_options.add_argument("--window-size=1280,2000")
            chrome_options.use_chromium = True
            driver = webdriver.Chrome(service=Service(), options=chrome_options)

            driver.get(self.url)
            timeout_sec = 10

            # テーブルのロードを待機
            wait = WebDriverWait(driver, timeout_sec)
            wait.until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, ".items-table table tbody tr")
                )
            )

            rows = driver.find_elements(By.CSS_SELECTOR, ".items-table table tbody tr")

            # 候補（build日時と発行元日時、発行元セル文字列、行WebElement）
            candidates: list[Tuple[Optional[int], Optional[datetime], str]] = []

            for row in rows:
                # アイテム列の item-name が "QTS" のみ対象（"QuTS hero" は除外）
                try:
                    item_name = row.find_element(By.CSS_SELECTOR, '[data-label="アイテム"] .item-name').text.strip()
                except Exception:
                    continue

                if item_name != "QTS":
                    continue

                # バージョン列
                version_text = ""
                try:
                    version_text = row.find_element(By.CSS_SELECTOR, '[data-label="バージョン"]').text.strip()
                except Exception:
                    pass

                # "build 20250715" のような 8桁日付を抽出
                build_match = re.search(r'build\s*(\d{8})', version_text, flags=re.IGNORECASE)
                build_yyyymmdd: Optional[int] = None
                if build_match:
                    try:
                        build_yyyymmdd = int(build_match.group(1))
                    except ValueError:
                        build_yyyymmdd = None

                # 発行元列（YYYY-MM-DD 形式を想定）
                publish_text = ""
                try:
                    publish_text = row.find_element(By.CSS_SELECTOR, '[data-label="発行元"]').text.strip()
                except Exception:
                    pass

                publish_dt: Optional[datetime] = None
                if publish_text:
                    try:
                        publish_dt = datetime.strptime(publish_text, "%Y-%m-%d")
                    except ValueError:
                        publish_dt = None  # 形式外は無視

                # QTS で、発行元の文字列があることを最低条件に候補化
                if publish_dt is not None:
                    candidates.append((build_yyyymmdd, publish_dt, publish_text))

            if not candidates:
                raise RuntimeError("QTS 行が見つからないか、発行元日付を取得できませんでした。")

            # 1) build yyyymmdd があるものを優先し最大を選ぶ
            # 2) それでも同率や未取得がある場合に発行元日付の最大を比較キーに含める
            # 比較キー: (has_build(1/0), build_yyyymmdd or 0, publish_dt)
            def sort_key(t: Tuple[Optional[int], Optional[datetime], str]):
                build_val = t[0] if t[0] is not None else 0
                has_build = 1 if t[0] is not None else 0
                pub_val = t[1] if t[1] is not None else datetime.min
                return (has_build, build_val, pub_val)

            best = max(candidates, key=sort_key)

            # best[1] が datetime（発行元）
            return best[1]  # type: ignore[return-value]
        except Exception as e:
            self.logger.error(e)
        finally:
            # driver が未生成でなければ終了
            if 'driver' in locals():
                driver.quit()