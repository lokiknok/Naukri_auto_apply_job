import csv
import time
import os
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, ElementClickInterceptedException

# ==========================================
# 1. CONFIGURATION
# ==========================================
NAUKRI_EMAIL = "lohithv0126@gmail.com"
NAUKRI_PASSWORD = "9043871380@l"

TELEGRAM_BOT_TOKEN = "8960516615:AAFLpXmVzK3rtl_R99wF31xtjgHrt9e_kYY"
TELEGRAM_CHAT_ID = "6272891729"

SEARCH_URL_KEYWORD = "python"
TARGET_TITLE_MATCH = "python"
MAX_PAGES_TO_SEARCH = 2

MY_DEFAULT_INFO = {
    "full_name": "Lohith",
    "email": "lohithv0126@gmail.com",
    "phone": "9043871380",
    "experience": "0",
    "notice_period": "0",
    "current_ctc": "0",
    "expected_ctc": "8",
    "city": "Tiruppur"
}

# CSV Report Containers
auto_applied_jobs = []
external_applied_jobs = []
manual_action_jobs = []

# ==========================================
# 2. TELEGRAM NOTIFIERS (TEXT & DOCUMENT)
# ==========================================
def send_telegram_alert(job_title, company, posted_date, url, status="APPLIED"):
    """
    Sends Telegram notifications categorized by application type.
    """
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
    
    api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown",
        "disable_web_page_preview": False
    }
    try:
        res = requests.post(api_url, data=payload, timeout=8)
        if res.status_code == 200:
            print("   -> [Telegram Alert Delivered]")
        else:
            print(f"   -> [Telegram Error]: Status code {res.status_code}")
    except Exception as e:
        print(f"   -> [Telegram Connection Error]: {e}")

def send_telegram_file(file_path, caption=""):
    """
    Sends a local file (e.g., CSV report) directly to Telegram.
    """
    if not os.path.exists(file_path):
        print(f"   -> [Telegram Error]: File not found: {file_path}")
        return

    api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument"
    
    try:
        with open(file_path, "rb") as file_to_send:
            payload = {
                "chat_id": TELEGRAM_CHAT_ID,
                "caption": caption
            }
            files = {
                "document": file_to_send
            }
            res = requests.post(api_url, data=payload, files=files, timeout=30)
            if res.status_code == 200:
                print(f"   -> [Telegram File Delivered]: {file_path}")
            else:
                print(f"   -> [Telegram File Error]: Status code {res.status_code}")
    except Exception as e:
        print(f"   -> [Telegram File Connection Error]: {e}")

# ==========================================
# 3. NAUKRI POPUP & QUESTIONNAIRE HANDLER
# ==========================================
def check_application_success(driver):
    """
    Checks if application was successfully submitted.
    Returns True if verified applied, False otherwise.
    """
    # 1. Success keywords in body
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

    # 2. Check if Apply button changed to Applied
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

def fill_naukri_questionnaire(driver, max_steps=7):
    """
    Iteratively answers dynamic questionnaire popups, chatbot drawers,
    and profile update prompts hosted inside Naukri.
    Returns True if popup successfully submitted/completed, False otherwise.
    """
    print("   -> Questionnaire / Drawer popup detected. Processing questions...")
    
    for step in range(max_steps):
        time.sleep(2)
        
        # Check if already succeeded mid-questionnaire
        if check_application_success(driver):
            print("   -> Success state confirmed during questionnaire processing.")
            return True

        # 1. Handle "Apply without updating" or "Skip" buttons on profile modals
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
                    btn_text = (sbtn.get_attribute("innerText") or sbtn.text).strip()
                    print(f"   -> Clicking skip/proceed option: '{btn_text}'")
                    driver.execute_script("arguments[0].click();", sbtn)
                    time.sleep(2)
                    break
            except:
                pass

        # 2. Fill text, numeric, and textarea inputs
        inputs = driver.find_elements(
            By.XPATH, 
            '//div[contains(@class,"drawer") or contains(@class,"chat") or contains(@class,"modal") or contains(@class,"tuple") or contains(@class,"bot")]'
            '//input[not(@type="hidden") and not(@type="radio") and not(@type="checkbox") and not(@type="submit")] | '
            '//div[contains(@class,"drawer") or contains(@class,"chat") or contains(@class,"modal") or contains(@class,"tuple") or contains(@class,"bot")]//textarea'
        )
        if not inputs:
            inputs = driver.find_elements(By.XPATH, '//input[@type="text" or @type="number" or not(@type)] | //textarea')

        filled_any_input = False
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
                            inp.send_keys(MY_DEFAULT_INFO["notice_period"])
                        elif "expected" in ctx or "exp ctc" in ctx or "target" in ctx:
                            inp.send_keys(MY_DEFAULT_INFO["expected_ctc"])
                        elif "current" in ctx or "cur ctc" in ctx:
                            inp.send_keys(MY_DEFAULT_INFO["current_ctc"])
                        elif "location" in ctx or "city" in ctx:
                            inp.send_keys(MY_DEFAULT_INFO["city"])
                        elif "phone" in ctx or "mobile" in ctx:
                            inp.send_keys(MY_DEFAULT_INFO["phone"])
                        elif "email" in ctx:
                            inp.send_keys(MY_DEFAULT_INFO["email"])
                        elif "name" in ctx:
                            inp.send_keys(MY_DEFAULT_INFO["full_name"])
                        elif inp.get_attribute("type") == "number":
                            inp.send_keys(MY_DEFAULT_INFO["experience"])
                        else:
                            inp.send_keys(MY_DEFAULT_INFO["experience"])
                        
                        filled_any_input = True
                        time.sleep(0.5)
            except:
                pass

        # 3. Handle Chip / Quick Option pills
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

        # 4. Handle radio buttons and checkboxes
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
                    time.sleep(0.5)
            except:
                pass

        # 5. Handle standard dropdowns (<select>)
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

        # 6. Click Submit / Next / Continue / Save / Apply in popup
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
        if check_application_success(driver):
            return True

        if not clicked and not filled_any_input:
            blocking_drawers = driver.find_elements(
                By.XPATH, 
                '//div[contains(@class,"drawer-wrapper") or contains(@class,"chatbot_Drawer") or contains(@class,"chat-container") or contains(@class,"modal-container")]'
            )
            is_visible = any(d.is_displayed() for d in blocking_drawers)
            if not is_visible:
                return check_application_success(driver)
            else:
                print("   -> Questionnaire requires manual review (unsupported/custom recruiter questions).")
                return False

    return check_application_success(driver)

# ==========================================
# 4. CORE APPLICATION & ROUTING ENGINE
# ==========================================
def process_job_application(driver):
    """
    Distinguishes between direct Naukri applications and external company site redirects.
    Ensures questionnaire popups are completed before claiming success.
    Returns: (is_handled, status_message, final_url)
    """
    time.sleep(2)

    # 1. Check if already applied
    if check_application_success(driver):
        print("   -> Status: Already Applied.")
        return False, "ALREADY APPLIED", driver.current_url

    # 2. Detect "Apply on company site" buttons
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
        print("   -> Identified: External Company Site Apply button.")
        initial_handles = list(driver.window_handles)
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", company_site_btns[0])
        time.sleep(1)
        driver.execute_script("arguments[0].click();", company_site_btns[0])
        time.sleep(3)
        
        current_handles = list(driver.window_handles)
        if len(current_handles) > len(initial_handles):
            driver.switch_to.window(current_handles[-1])
        
        external_url = driver.current_url
        print(f"   -> Redirect Link Captured: {external_url}")
        return True, "EXTERNAL COMPANY SITE (MANUAL APPLY)", external_url

    # 3. Detect Direct Naukri Apply Button
    # Note: Naukri uses id="apply-button" with class="styles_apply-button... apply-button"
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
        print(f"   -> Found Direct Apply Button: '{btn_label}'")
        
        # Check if button is for company site
        if "company site" in btn_label.lower() or "website" in btn_label.lower():
            initial_handles = list(driver.window_handles)
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", valid_apply_btn)
            time.sleep(1)
            driver.execute_script("arguments[0].click();", valid_apply_btn)
            time.sleep(3)
            current_handles = list(driver.window_handles)
            if len(current_handles) > len(initial_handles):
                driver.switch_to.window(current_handles[-1])
            external_url = driver.current_url
            return True, "EXTERNAL COMPANY SITE (MANUAL APPLY)", external_url

        # Scroll into view and click
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", valid_apply_btn)
        time.sleep(1)
        driver.execute_script("arguments[0].click();", valid_apply_btn)
        time.sleep(3)

        # 4. Handle questionnaire / chatbot / profile update popup if opened
        popup_elements = driver.find_elements(
            By.XPATH, 
            '//div[contains(@class,"drawer") or contains(@class,"chat") or contains(@class,"modal") or contains(@class,"tuple") or contains(@class,"bot")]'
        )
        has_popup = any(p.is_displayed() for p in popup_elements)

        if has_popup:
            success = fill_naukri_questionnaire(driver)
            if success:
                print("   -> Status: Successfully answered questionnaire and applied.")
                return True, "AUTO-APPLIED ON NAUKRI", driver.current_url
            else:
                print("   -> Status: Popup requires manual input. Alerting via Telegram.")
                return True, "POPUP REQUIRES MANUAL ACTION", driver.current_url

        time.sleep(2)
        if check_application_success(driver):
            print("   -> Status: Successfully auto-applied (direct).")
            return True, "AUTO-APPLIED ON NAUKRI", driver.current_url
        else:
            if len(driver.window_handles) > 2:
                driver.switch_to.window(driver.window_handles[-1])
                external_url = driver.current_url
                print(f"   -> External redirect detected on apply click: {external_url}")
                return True, "EXTERNAL COMPANY SITE (MANUAL APPLY)", external_url

            print("   -> Status: Unconfirmed application state. Flagged for manual check.")
            return True, "POPUP REQUIRES MANUAL ACTION", driver.current_url

    print("   -> Status: Skipped. No apply button matched.")
    return False, "NO APPLY BUTTON FOUND", driver.current_url

# ==========================================
# 5. CSV REPORT GENERATOR & TELEGRAM DISPATCHER
# ==========================================
def save_and_send_csv_reports(auto_list, external_list, manual_list):
    """Exports structured data to CSV files and sends them to Telegram."""
    headers = ["Job Title", "Company", "Posted Date", "URL", "Status"]

    auto_filename = "naukri_auto_applied_report.csv"
    external_filename = "naukri_external_apply_report.csv"
    manual_filename = "naukri_manual_action_report.csv"

    # 1. Write Direct Auto-Applied Report
    with open(auto_filename, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        for job in auto_list:
            writer.writerow([job["title"], job["company"], job["posted"], job["url"], job["status"]])

    # 2. Write External Company Site Report
    with open(external_filename, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        for job in external_list:
            writer.writerow([job["title"], job["company"], job["posted"], job["url"], job["status"]])

    # 3. Write Manual Action / Popup Report
    with open(manual_filename, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        for job in manual_list:
            writer.writerow([job["title"], job["company"], job["posted"], job["url"], job["status"]])

    print("\n==========================================")
    print("      CSV REPORTS GENERATED SUCCESSFULLY   ")
    print("==========================================")
    print(f"1. Direct Auto-Applied CSV : {auto_filename} ({len(auto_list)} entries)")
    print(f"2. External Apply CSV      : {external_filename} ({len(external_list)} entries)")
    print(f"3. Manual / Popup CSV      : {manual_filename} ({len(manual_list)} entries)")

    # 4. Send CSV files to Telegram
    print("\nSending CSV reports to Telegram...")
    if auto_list:
        send_telegram_file(auto_filename, caption=f"📊 *Auto-Applied Jobs Report* ({len(auto_list)} entries)")
    else:
        print("   -> Auto-Applied CSV is empty. Skipping Telegram upload.")

    if external_list:
        send_telegram_file(external_filename, caption=f"🔗 *External Apply Jobs Report* ({len(external_list)} entries)")
    else:
        print("   -> External Apply CSV is empty. Skipping Telegram upload.")

    if manual_list:
        send_telegram_file(manual_filename, caption=f"⚠️ *Manual Action / Questionnaire Report* ({len(manual_list)} entries)")
    else:
        print("   -> Manual Action CSV is empty. Skipping Telegram upload.")

# ==========================================
# 6. MAIN AUTOMATION RUNNER
# ==========================================
chrome_options = webdriver.ChromeOptions()
chrome_options.add_argument("--disable-notifications")
chrome_options.add_argument("--start-maximized")
chrome_options.add_argument("--disable-popup-blocking")

driver = webdriver.Chrome(options=chrome_options)
wait = WebDriverWait(driver, 15)

try:
    print("Logging into Naukri...")
    driver.get("https://www.naukri.com/nlogin/login")
    
    username_el = wait.until(EC.presence_of_element_located((By.ID, "usernameField")))
    username_el.clear()
    username_el.send_keys(NAUKRI_EMAIL)
    
    password_el = driver.find_element(By.ID, "passwordField")
    password_el.clear()
    password_el.send_keys(NAUKRI_PASSWORD)
    
    driver.find_element(By.XPATH, '//button[@type="submit"]').click()
    
    # Wait for login completion
    print("Waiting for login to complete...")
    login_done = False
    for _ in range(12):
        time.sleep(1)
        if "nlogin/login" not in driver.current_url.lower():
            login_done = True
            break
    
    if not login_done:
        print("Note: Still on login page. If CAPTCHA or OTP appeared, please complete it...")
        time.sleep(8)
    else:
        print("Login confirmed!")

    for page in range(1, MAX_PAGES_TO_SEARCH + 1):
        print(f"\n--- Scanning Page {page} ---")
        if page == 1:
            search_url = f"https://www.naukri.com/{SEARCH_URL_KEYWORD}-jobs"
        else:
            search_url = f"https://www.naukri.com/{SEARCH_URL_KEYWORD}-jobs-{page}"

        driver.get(search_url)
        
        # Explicit wait for job cards to load dynamically
        try:
            driver.execute_script("window.scrollBy(0, 300);")
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.srp-jobtuple-wrapper, div[data-job-id], div.cust-job-tuple")))
            time.sleep(2)
        except TimeoutException:
            print(f"Warning: Timed out waiting for job cards on page {page}. Retrying with scroll...")
            driver.execute_script("window.scrollBy(0, 500);")
            time.sleep(3)

        job_cards = driver.find_elements(By.CSS_SELECTOR, "div.srp-jobtuple-wrapper, div[data-job-id]")
        if not job_cards:
            print(f"No job cards found on page {page}.")
            continue

        print(f"Discovered {len(job_cards)} job cards on page {page}.")

        for index in range(len(job_cards)):
            try:
                cards = driver.find_elements(By.CSS_SELECTOR, "div.srp-jobtuple-wrapper, div[data-job-id]")
                if index >= len(cards):
                    break
                
                card = cards[index]
                title_elem = card.find_element(By.XPATH, ".//a[contains(@class, 'title')]")
                job_title = (title_elem.get_attribute("innerText") or title_elem.text).strip()
                
                # Extract Company Name
                try:
                    comp_elem = card.find_element(By.XPATH, ".//a[contains(@class, 'comp-name')]")
                    company = (comp_elem.get_attribute("innerText") or comp_elem.text).strip()
                except:
                    company = "Unknown Company"

                # Extract Announcement / Posted Date
                try:
                    date_elem = card.find_element(By.XPATH, ".//span[contains(@class, 'type') or contains(@class, 'timestamp') or contains(@class, 'job-post-day') or contains(@class, 'date')]")
                    posted_date = (date_elem.get_attribute("innerText") or date_elem.text).strip()
                except:
                    posted_date = "Recently Posted"

                if TARGET_TITLE_MATCH.lower() not in job_title.lower():
                    continue

                print(f"\n[{index+1}/{len(job_cards)}] Target Found: {job_title} at {company} (Posted: {posted_date})")

                # Open job details tab
                job_url = title_elem.get_attribute("href")
                driver.execute_script("window.open(arguments[0], '_blank');", job_url)
                time.sleep(3)

                driver.switch_to.window(driver.window_handles[-1])

                # Process Application Strategy
                should_notify, status_msg, final_url = process_job_application(driver)
                
                job_data = {
                    "title": job_title,
                    "company": company,
                    "posted": posted_date,
                    "url": final_url,
                    "status": status_msg
                }

                # Record to CSV lists & Send Telegram Notification accurately
                if "EXTERNAL" in status_msg:
                    external_applied_jobs.append(job_data)
                    send_telegram_alert(job_title, company, posted_date, final_url, status=status_msg)
                elif "AUTO-APPLIED" in status_msg:
                    auto_applied_jobs.append(job_data)
                    send_telegram_alert(job_title, company, posted_date, final_url, status=status_msg)
                elif "MANUAL" in status_msg or "POPUP" in status_msg:
                    manual_action_jobs.append(job_data)
                    send_telegram_alert(job_title, company, posted_date, final_url, status=status_msg)

                # Return cleanly to main search tab
                while len(driver.window_handles) > 1:
                    driver.switch_to.window(driver.window_handles[-1])
                    driver.close()
                driver.switch_to.window(driver.window_handles[0])
                time.sleep(1)

            except Exception as e:
                print(f"   -> Exception handled: {e}")
                while len(driver.window_handles) > 1:
                    driver.switch_to.window(driver.window_handles[-1])
                    driver.close()
                driver.switch_to.window(driver.window_handles[0])
                continue

except Exception as e:
    print(f"Critical execution failure: {e}")
finally:
    try:
        driver.quit()
    except:
        pass
    # Save CSV reports and send them to Telegram
    save_and_send_csv_reports(auto_applied_jobs, external_applied_jobs, manual_action_jobs)
    print("\nAutomation task completed cleanly.")
