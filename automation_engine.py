import os
import csv
import time
import json
import threading
import requests
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

class AutomationEngine:
    def __init__(self, config_path="config.json"):
        self.config_path = config_path
        self.config = self.load_config()
        
        self.state = "ready"  # ready | running | paused | completed | error
        self.is_paused = False
        self.stop_requested = False
        
        self.stats = {
            "scanned": 0,
            "matched": 0,
            "applied": 0,
            "external": 0,
            "manual": 0
        }
        
        self.current_job = {
            "title": "",
            "company": "",
            "step": "Idle",
            "progress": 0
        }
        
        self.activity_feed = []
        self.auto_applied_jobs = []
        self.external_applied_jobs = []
        self.manual_action_jobs = []
        
        self.thread = None
        self.driver = None

    def load_config(self):
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def save_config(self, new_config):
        self.config.update(new_config)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=2)

    def log_activity(self, status_type, title, company, url=""):
        now_str = datetime.now().strftime("%H:%M:%S")
        if "EXTERNAL" in status_type:
            icon = "🔗"
            badge = "External Site"
            badge_class = "sky"
        elif "AUTO-APPLIED" in status_type:
            icon = "✅"
            badge = "Auto Applied"
            badge_class = "emerald"
        elif "MANUAL" in status_type or "POPUP" in status_type:
            icon = "⚠️"
            badge = "Manual Action"
            badge_class = "amber"
        else:
            icon = "ℹ️"
            badge = "Scanned"
            badge_class = "slate"

        item = {
            "icon": icon,
            "badge": badge,
            "badge_class": badge_class,
            "title": title,
            "company": company,
            "time": now_str,
            "url": url
        }
        self.activity_feed.insert(0, item)
        if len(self.activity_feed) > 100:
            self.activity_feed.pop()

    def send_telegram_alert(self, job_title, company, posted_date, url, status="APPLIED"):
        token = self.config.get("telegram_bot_token")
        chat_id = self.config.get("telegram_chat_id")
        if not token or not chat_id:
            return

        if "EXTERNAL" in status:
            icon = "🔗"
            header = "*ACTION REQUIRED: APPLY ON COMPANY SITE*"
            instructions = "👇 *Click the link below to manually complete application:*"
        elif "AUTO-APPLIED" in status:
            icon = "✅"
            header = "*AUTO-APPLIED ON NAUKRI*"
            instructions = "⚡ *Application completed automatically.*"
        elif "MANUAL" in status or "POPUP" in status:
            icon = "⚠️"
            header = "*ACTION REQUIRED: POPUP / QUESTIONNAIRE*"
            instructions = "📝 *This job has specific recruiter questions or requires profile info. Click below to complete:*"
        else:
            icon = "ℹ️"
            header = "*JOB UPDATE*"
            instructions = ""

        message = (
            f"{icon} {header}\n\n"
            f"📌 *Role:* {job_title}\n"
            f"🏢 *Company:* {company}\n"
            f"📅 *Posted:* {posted_date}\n"
            f"⚡ *Status:* {status}\n\n"
            f"{instructions}\n"
            f"🔗 [Direct Job Link]({url})"
        )
        api_url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "Markdown",
            "disable_web_page_preview": False
        }
        try:
            requests.post(api_url, data=payload, timeout=8)
        except Exception as e:
            print(f"Telegram error: {e}")

    def send_telegram_file(self, file_path, caption=""):
        token = self.config.get("telegram_bot_token")
        chat_id = self.config.get("telegram_chat_id")
        if not token or not chat_id or not os.path.exists(file_path):
            return
        api_url = f"https://api.telegram.org/bot{token}/sendDocument"
        try:
            with open(file_path, "rb") as f:
                payload = {"chat_id": chat_id, "caption": caption}
                files = {"document": f}
                requests.post(api_url, data=payload, files=files, timeout=30)
        except Exception as e:
            print(f"Telegram file error: {e}")

    def check_application_success(self, driver):
        success_keywords = [
            "already applied",
            "applied successfully",
            "application sent",
            "successfully applied",
            "application submitted",
            "applied to this job",
            "your application has been sent",
            "you have applied"
        ]
        try:
            page_text = driver.find_element(By.TAG_NAME, "body").text.lower()
            for kw in success_keywords:
                if kw in page_text:
                    return True
        except:
            pass

        try:
            applied_buttons = driver.find_elements(
                By.XPATH,
                '//button[@id="already-applied" or contains(@class, "already-applied") or contains(@class, "applied")] | '
                '//button[contains(translate(., "APPLIED", "applied"), "applied") and not(contains(translate(., "APPLY NOW", "apply now"), "apply now"))] | '
                '//span[contains(translate(., "APPLIED", "applied"), "applied")]'
            )
            for btn in applied_buttons:
                if btn.is_displayed():
                    btn_txt = (btn.get_attribute("innerText") or btn.text or "").strip().lower()
                    if "applied" in btn_txt and "apply" != btn_txt and "apply on" not in btn_txt:
                        return True
        except:
            pass
        return False

    def fill_naukri_questionnaire(self, driver, max_steps=7):
        profile = self.config.get("candidate_profile", {})
        self.current_job["step"] = "Answering dynamic recruiter questionnaire..."
        
        for step in range(max_steps):
            if self.stop_requested:
                return False
            time.sleep(2)
            
            if self.check_application_success(driver):
                return True

            # 1. Skip profile update if possible
            skip_btns = driver.find_elements(
                By.XPATH,
                '//button[contains(translate(., "SKIP", "skip"), "skip") or '
                'contains(translate(., "WITHOUT UPDATING", "without updating"), "without updating") or '
                'contains(translate(., "PROCEED ANYWAY", "proceed anyway"), "proceed anyway")] | '
                '//a[contains(translate(., "SKIP", "skip"), "skip") or '
                'contains(translate(., "WITHOUT UPDATING", "without updating"), "without updating")]'
            )
            for sbtn in skip_btns:
                try:
                    if sbtn.is_displayed():
                        driver.execute_script("arguments[0].click();", sbtn)
                        time.sleep(2)
                        break
                except:
                    pass

            # 2. Text & numeric inputs
            inputs = driver.find_elements(
                By.XPATH, 
                '//div[contains(@class,"drawer") or contains(@class,"chat") or contains(@class,"modal") or contains(@class,"tuple") or contains(@class,"bot")]'
                '//input[not(@type="hidden") and not(@type="radio") and not(@type="checkbox") and not(@type="submit")] | '
                '//div[contains(@class,"drawer") or contains(@class,"chat") or contains(@class,"modal") or contains(@class,"tuple") or contains(@class,"bot")]//textarea'
            )
            if not inputs:
                inputs = driver.find_elements(By.XPATH, '//input[@type="text" or @type="number" or not(@type)] | //textarea')

            filled = False
            for inp in inputs:
                try:
                    if inp.is_displayed() and inp.is_enabled():
                        val = inp.get_attribute("value")
                        if not val:
                            placeholder = (inp.get_attribute("placeholder") or "").lower()
                            name = (inp.get_attribute("name") or "").lower()
                            aria_label = (inp.get_attribute("aria-label") or "").lower()
                            ctx = f"{placeholder} {name} {aria_label}"
                            try:
                                parent_txt = inp.find_element(By.XPATH, "./ancestor::div[1]").text.lower()
                                ctx += f" {parent_txt}"
                            except:
                                pass

                            inp.clear()
                            if "notice" in ctx:
                                inp.send_keys(str(profile.get("notice_period", "0")))
                            elif "expected" in ctx or "exp ctc" in ctx or "target" in ctx:
                                inp.send_keys(str(profile.get("expected_ctc", "8")))
                            elif "current" in ctx or "cur ctc" in ctx:
                                inp.send_keys(str(profile.get("current_ctc", "0")))
                            elif "location" in ctx or "city" in ctx:
                                inp.send_keys(str(profile.get("city", "Tiruppur")))
                            elif "phone" in ctx or "mobile" in ctx:
                                inp.send_keys(str(profile.get("phone", "")))
                            elif "email" in ctx:
                                inp.send_keys(str(profile.get("email", "")))
                            elif "name" in ctx:
                                inp.send_keys(str(profile.get("full_name", "Lohith")))
                            else:
                                inp.send_keys(str(profile.get("experience", "0")))
                            filled = True
                            time.sleep(0.4)
                except:
                    pass

            # 3. Chips / Pills
            chips = driver.find_elements(
                By.XPATH,
                '//div[contains(@class,"drawer") or contains(@class,"chat") or contains(@class,"bot")]'
                '//*[contains(@class,"chip") or contains(@class,"option") or contains(@class,"pill") or contains(@class,"badge")]'
            )
            for chip in chips:
                try:
                    if chip.is_displayed():
                        txt = (chip.get_attribute("innerText") or chip.text).strip().lower()
                        if txt in ["yes", "immediate", "0-15 days", "15 days", "0", "full time"]:
                            driver.execute_script("arguments[0].click();", chip)
                            time.sleep(1)
                            break
                except:
                    pass

            # 4. Radios
            radios = driver.find_elements(
                By.XPATH,
                '//div[contains(@class,"drawer") or contains(@class,"chat") or contains(@class,"modal") or contains(@class,"tuple") or contains(@class,"bot")]'
                '//input[@type="radio" or @type="checkbox"]'
            )
            for radio in radios:
                try:
                    if radio.is_displayed() and not radio.is_selected():
                        try:
                            parent_txt = radio.find_element(By.XPATH, "./ancestor::label | ./ancestor::div[1]").text.lower()
                            if "no" in parent_txt and "yes" not in parent_txt:
                                continue
                        except:
                            pass
                        driver.execute_script("arguments[0].click();", radio)
                        time.sleep(0.4)
                except:
                    pass

            # 5. Dropdowns
            selects = driver.find_elements(By.XPATH, '//select')
            for sel in selects:
                try:
                    if sel.is_displayed():
                        options = sel.find_elements(By.TAG_NAME, "option")
                        if len(options) > 1:
                            for opt in options[1:]:
                                if opt.get_attribute("value"):
                                    opt.click()
                                    break
                except:
                    pass

            # 6. Action buttons
            action_btns = driver.find_elements(
                By.XPATH, 
                '//div[contains(@class,"drawer") or contains(@class,"chat") or contains(@class,"modal") or contains(@class,"tuple") or contains(@class,"bot")]'
                '//button[contains(translate(., "SUBMIT", "submit"), "submit") or '
                'contains(translate(., "CONTINUE", "continue"), "continue") or '
                'contains(translate(., "SAVE", "save"), "save") or '
                'contains(translate(., "NEXT", "next"), "next") or '
                'contains(translate(., "APPLY", "apply"), "apply") or '
                'contains(translate(., "SEND", "send"), "send")] | '
                '//button[contains(@class,"send") or contains(@class,"submit") or contains(@class,"apply")]'
            )
            clicked = False
            for btn in action_btns:
                try:
                    if btn.is_displayed() and btn.is_enabled():
                        driver.execute_script("arguments[0].click();", btn)
                        clicked = True
                        time.sleep(2)
                        break
                except:
                    pass

            time.sleep(1.5)
            if self.check_application_success(driver):
                return True

            if not clicked and not filled:
                blocking = driver.find_elements(
                    By.XPATH, 
                    '//div[contains(@class,"drawer-wrapper") or contains(@class,"chatbot_Drawer") or contains(@class,"chat-container") or contains(@class,"modal-container")]'
                )
                if not any(d.is_displayed() for d in blocking):
                    return self.check_application_success(driver)
                else:
                    return False

        return self.check_application_success(driver)

    def process_job_application(self, driver):
        time.sleep(2)
        if self.check_application_success(driver):
            return False, "ALREADY APPLIED", driver.current_url

        # Company site button
        company_site_btns = driver.find_elements(
            By.XPATH, 
            '//button[@id="company-site-button" or contains(@class, "company-site") or '
            'contains(translate(., "COMPANY SITE", "company site"), "company site") or '
            'contains(translate(., "WEBSITE", "website"), "website") or '
            'contains(translate(., "EXTERNAL", "external"), "external")] | '
            '//a[contains(translate(., "COMPANY SITE", "company site"), "company site") or '
            'contains(translate(., "WEBSITE", "website"), "website")]'
        )
        if company_site_btns and company_site_btns[0].is_displayed():
            initial_handles = list(driver.window_handles)
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", company_site_btns[0])
            time.sleep(1)
            driver.execute_script("arguments[0].click();", company_site_btns[0])
            time.sleep(3)
            current_handles = list(driver.window_handles)
            if len(current_handles) > len(initial_handles):
                driver.switch_to.window(current_handles[-1])
            external_url = driver.current_url
            return True, "EXTERNAL COMPANY SITE (MANUAL APPLY)", external_url

        # Direct apply
        apply_candidates = driver.find_elements(
            By.XPATH,
            '//button[@id="apply-button"] | '
            '//button[contains(@class, "apply-button") and not(contains(@class, "save")) and not(contains(@class, "bookmark"))] | '
            '//button[contains(translate(., "APPLY", "apply"), "apply") and not(contains(translate(., "SAVE", "save"), "save"))] | '
            '//a[contains(@class, "apply-button") and not(contains(@class, "save"))]'
        )
        valid_apply_btn = None
        for btn in apply_candidates:
            try:
                btn_txt = (btn.get_attribute("innerText") or btn.text or "").strip().lower()
                if "save" not in btn_txt and "bookmark" not in btn_txt and "applied" not in btn_txt and btn.is_displayed():
                    valid_apply_btn = btn
                    break
            except:
                continue

        if valid_apply_btn:
            btn_label = (valid_apply_btn.get_attribute("innerText") or valid_apply_btn.text or "Apply").strip()
            if "company site" in btn_label.lower() or "website" in btn_label.lower():
                initial_handles = list(driver.window_handles)
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", valid_apply_btn)
                time.sleep(1)
                driver.execute_script("arguments[0].click();", valid_apply_btn)
                time.sleep(3)
                current_handles = list(driver.window_handles)
                if len(current_handles) > len(initial_handles):
                    driver.switch_to.window(current_handles[-1])
                return True, "EXTERNAL COMPANY SITE (MANUAL APPLY)", driver.current_url

            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", valid_apply_btn)
            time.sleep(1)
            driver.execute_script("arguments[0].click();", valid_apply_btn)
            time.sleep(3)

            # Check questionnaire
            popup_elements = driver.find_elements(
                By.XPATH, 
                '//div[contains(@class,"drawer") or contains(@class,"chat") or contains(@class,"modal") or contains(@class,"tuple") or contains(@class,"bot")]'
            )
            has_popup = any(p.is_displayed() for p in popup_elements)

            if has_popup:
                success = self.fill_naukri_questionnaire(driver)
                if success:
                    return True, "AUTO-APPLIED ON NAUKRI", driver.current_url
                else:
                    return True, "POPUP REQUIRES MANUAL ACTION", driver.current_url

            time.sleep(2)
            if self.check_application_success(driver):
                return True, "AUTO-APPLIED ON NAUKRI", driver.current_url
            else:
                if len(driver.window_handles) > 2:
                    driver.switch_to.window(driver.window_handles[-1])
                    return True, "EXTERNAL COMPANY SITE (MANUAL APPLY)", driver.current_url
                return True, "POPUP REQUIRES MANUAL ACTION", driver.current_url

        return False, "NO APPLY BUTTON FOUND", driver.current_url

    def save_reports(self):
        headers = ["Job Title", "Company", "Posted Date", "URL", "Status"]
        auto_file = "naukri_auto_applied_report.csv"
        ext_file = "naukri_external_apply_report.csv"
        man_file = "naukri_manual_action_report.csv"

        with open(auto_file, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(headers)
            for j in self.auto_applied_jobs:
                w.writerow([j["title"], j["company"], j["posted"], j["url"], j["status"]])

        with open(ext_file, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(headers)
            for j in self.external_applied_jobs:
                w.writerow([j["title"], j["company"], j["posted"], j["url"], j["status"]])

        with open(man_file, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(headers)
            for j in self.manual_action_jobs:
                w.writerow([j["title"], j["company"], j["posted"], j["url"], j["status"]])

        # Send to Telegram
        if self.auto_applied_jobs:
            self.send_telegram_file(auto_file, caption=f"📊 *Auto-Applied Jobs Report* ({len(self.auto_applied_jobs)} entries)")
        if self.external_applied_jobs:
            self.send_telegram_file(ext_file, caption=f"🔗 *External Apply Report* ({len(self.external_applied_jobs)} entries)")
        if self.manual_action_jobs:
            self.send_telegram_file(man_file, caption=f"⚠️ *Manual Action Report* ({len(self.manual_action_jobs)} entries)")

    def run_worker(self):
        self.state = "running"
        self.stop_requested = False
        self.is_paused = False
        
        # Reset counters
        self.stats = {"scanned": 0, "matched": 0, "applied": 0, "external": 0, "manual": 0}
        self.auto_applied_jobs = []
        self.external_applied_jobs = []
        self.manual_action_jobs = []

        chrome_opts = webdriver.ChromeOptions()
        chrome_opts.add_argument("--disable-notifications")
        chrome_opts.add_argument("--disable-popup-blocking")
        if self.config.get("headless_mode", False):
            chrome_opts.add_argument("--headless=new")
        else:
            chrome_opts.add_argument("--start-maximized")

        try:
            self.current_job = {"title": "Initializing Browser", "company": "Naukri", "step": "Connecting...", "progress": 5}
            self.driver = webdriver.Chrome(options=chrome_opts)
            wait = WebDriverWait(self.driver, 15)

            # Login
            email = self.config.get("naukri_email")
            pwd = self.config.get("naukri_password")
            self.current_job = {"title": "Logging in to Naukri", "company": "Naukri", "step": "Authenticating credentials...", "progress": 10}
            
            self.driver.get("https://www.naukri.com/nlogin/login")
            u_el = wait.until(EC.presence_of_element_located((By.ID, "usernameField")))
            u_el.clear()
            u_el.send_keys(email)
            p_el = self.driver.find_element(By.ID, "passwordField")
            p_el.clear()
            p_el.send_keys(pwd)
            self.driver.find_element(By.XPATH, '//button[@type="submit"]').click()

            for _ in range(12):
                if self.stop_requested:
                    break
                time.sleep(1)
                if "nlogin/login" not in self.driver.current_url.lower():
                    break

            keyword = self.config.get("search_keyword", "python")
            target_match = self.config.get("target_role", "python")
            max_pages = int(self.config.get("pages_to_search", 2))

            for page in range(1, max_pages + 1):
                if self.stop_requested:
                    break

                while self.is_paused and not self.stop_requested:
                    self.current_job["step"] = "Paused by user"
                    time.sleep(1)

                page_url = f"https://www.naukri.com/{keyword}-jobs" if page == 1 else f"https://www.naukri.com/{keyword}-jobs-{page}"
                self.current_job = {
                    "title": f"Scanning Search Page {page}/{max_pages}",
                    "company": "Naukri Engine",
                    "step": "Loading job listings...",
                    "progress": int((page / max_pages) * 85)
                }

                self.driver.get(page_url)
                try:
                    self.driver.execute_script("window.scrollBy(0, 300);")
                    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.srp-jobtuple-wrapper, div[data-job-id], div.cust-job-tuple")))
                    time.sleep(2)
                except TimeoutException:
                    self.driver.execute_script("window.scrollBy(0, 500);")
                    time.sleep(3)

                cards = self.driver.find_elements(By.CSS_SELECTOR, "div.srp-jobtuple-wrapper, div[data-job-id]")
                if not cards:
                    continue

                for index in range(len(cards)):
                    if self.stop_requested:
                        break

                    while self.is_paused and not self.stop_requested:
                        self.current_job["step"] = "Paused by user"
                        time.sleep(1)

                    try:
                        fresh_cards = self.driver.find_elements(By.CSS_SELECTOR, "div.srp-jobtuple-wrapper, div[data-job-id]")
                        if index >= len(fresh_cards):
                            break
                        card = fresh_cards[index]
                        self.stats["scanned"] += 1

                        title_elem = card.find_element(By.XPATH, ".//a[contains(@class, 'title')]")
                        job_title = (title_elem.get_attribute("innerText") or title_elem.text).strip()

                        try:
                            comp_elem = card.find_element(By.XPATH, ".//a[contains(@class, 'comp-name')]")
                            company = (comp_elem.get_attribute("innerText") or comp_elem.text).strip()
                        except:
                            company = "Company"

                        try:
                            date_elem = card.find_element(By.XPATH, ".//span[contains(@class, 'type') or contains(@class, 'timestamp') or contains(@class, 'job-post-day') or contains(@class, 'date')]")
                            posted_date = (date_elem.get_attribute("innerText") or date_elem.text).strip()
                        except:
                            posted_date = "Recently"

                        # Check filter
                        if target_match.lower() not in job_title.lower():
                            continue

                        self.stats["matched"] += 1
                        self.current_job = {
                            "title": f"{job_title} @ {company}",
                            "company": company,
                            "step": "Evaluating apply route...",
                            "progress": min(95, int(15 + (self.stats['scanned'] / (max_pages * 20)) * 80))
                        }

                        # Open tab
                        job_url = title_elem.get_attribute("href")
                        self.driver.execute_script("window.open(arguments[0], '_blank');", job_url)
                        time.sleep(3)
                        self.driver.switch_to.window(self.driver.window_handles[-1])

                        should_notify, status_msg, final_url = self.process_job_application(self.driver)
                        
                        job_data = {
                            "title": job_title,
                            "company": company,
                            "posted": posted_date,
                            "url": final_url,
                            "status": status_msg
                        }

                        if "EXTERNAL" in status_msg:
                            self.stats["external"] += 1
                            self.external_applied_jobs.append(job_data)
                            self.log_activity("EXTERNAL", job_title, company, final_url)
                            self.send_telegram_alert(job_title, company, posted_date, final_url, status_msg)
                        elif "AUTO-APPLIED" in status_msg:
                            self.stats["applied"] += 1
                            self.auto_applied_jobs.append(job_data)
                            self.log_activity("AUTO-APPLIED", job_title, company, final_url)
                            self.send_telegram_alert(job_title, company, posted_date, final_url, status_msg)
                        elif "MANUAL" in status_msg or "POPUP" in status_msg:
                            self.stats["manual"] += 1
                            self.manual_action_jobs.append(job_data)
                            self.log_activity("MANUAL", job_title, company, final_url)
                            self.send_telegram_alert(job_title, company, posted_date, final_url, status_msg)

                        # Close tab
                        while len(self.driver.window_handles) > 1:
                            self.driver.switch_to.window(self.driver.window_handles[-1])
                            self.driver.close()
                        self.driver.switch_to.window(self.driver.window_handles[0])
                        time.sleep(1)

                    except Exception as e:
                        print(f"Card error: {e}")
                        while len(self.driver.window_handles) > 1:
                            self.driver.switch_to.window(self.driver.window_handles[-1])
                            self.driver.close()
                        self.driver.switch_to.window(self.driver.window_handles[0])
                        continue

            self.current_job = {"title": "Completed", "company": "All Pages", "step": "Finalizing CSV reports...", "progress": 100}
            self.save_reports()
            self.state = "completed"

        except Exception as e:
            print(f"Automation execution error: {e}")
            self.state = "error"
            self.current_job["step"] = f"Error: {e}"
        finally:
            if self.driver:
                try:
                    self.driver.quit()
                except:
                    pass
            self.driver = None

    def start(self):
        if self.state == "running":
            return False
        self.thread = threading.Thread(target=self.run_worker, daemon=True)
        self.thread.start()
        return True

    def toggle_pause(self):
        if self.state == "running":
            self.is_paused = not self.is_paused
            return self.is_paused
        return False

    def stop(self):
        self.stop_requested = True
        self.state = "ready"
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None

