import json
import logging
import time
from urllib.parse import unquote

from selenium.webdriver import ActionChains

from Features.CaseSearch.constants import *
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from common_utilities.hq_login.login_page import LoginPage
from common_utilities.selenium.base_page import BasePage

""""Contains common  page elements and functions related to webapps actions"""


class WebApps(BasePage):

    def __init__(self, driver, settings):
        super().__init__(driver)
        self.settings = settings

        self.title = "//title[text()='{}']"
        self.current_page = "//a[@aria-current='page' and contains(.,'{}')]"
        self.content_container = (By.XPATH, "//div[@id='content-container']")
        self.app_name_format = "//div[@aria-label='{}']//div/h3"
        self.app_header_format = "//*[contains(@class,'title')][contains(text(),'{}')]"
        self.menu_name_format = '//*[contains(@class,"name")]/*[contains(.,"{}")]'
        self.menu_name_header_format = '//*[contains(text(),"{}")]'
        self.form_name_format = "//h3[contains(text(), '{}')]"
        self.form_name_header_format = "//h1[contains(text(), '{}')]"
        self.case_name_format = "//div[@id='module-case-list']//*[contains(text(),'{}')]"
        self.breadcrumb_format = "//li[contains(@class,'breadcrumb')][contains(text(),'{}') or ./a[contains(.,'{}')]]"
        self.answer_format = "(//label[.//span[text()='{}']]/following-sibling::div//{})"
        self.per_answer_format = "(//label[.//span[text()='{}']]/following-sibling::div//{})[{}]"

        self.setting_button = (By.XPATH, "//h3[contains(@id,'setting')]")
        self.sync_button = (By.XPATH, "//button[contains(@class,'sync')]")
        self.done_button = (By.XPATH, "//button[contains(@class,'done')]")
        self.sync = (By.XPATH, "//h3[contains(text(), 'Sync')]")
        self.sync_success_message = (By.XPATH, "(//div[text()='User Data successfully synced.'])[1]")

        self.form_submit = (By.XPATH, "//div[contains(@id,'submit')]//button[contains(@class,'submit')]")
        self.form_submission_successful = (By.XPATH, "//div[contains(@class,'alert-success')][contains(text(), 'successfully saved') or .//p[contains(text(), 'successfully saved')]]")
        self.form_500_error = (By.XPATH, "//*[contains(text(),'500 :')]")
        self.search_all_cases_button = (By.XPATH,
                                        "(//*[contains(text(),'Search All')]//parent::div[@class='case-list-action-button btn-group formplayer-request']/button)[1]")
        self.search_again_button = (By.XPATH,
                                    "(//*[contains(text(),'Search Again')]//parent::div[@class='case-list-action-button btn-group formplayer-request']/button)[1]")
        self.clear_case_search_page = (By.XPATH, "//button[@id='query-clear-button']")
        self.submit_on_case_search_page = (By.XPATH, "//button[@type='submit' and @id='query-submit-button']")
        self.case_list = (By.XPATH, "//div[contains(@id,'results')][//tbody or //section[contains(@class,'list')]]")#"//table[@class='table module-table module-table-case-list']")
        self.omni_search_input = (By.ID, "searchText")
        self.omni_search_button = (By.ID, "case-list-search-button")
        self.continue_button = (By.XPATH, "//button[@id='select-case']")
        self.first_case_on_list = (By.XPATH, "(//*[@class='module-case-list-column'])[1]")

        self.webapps_home = (By.XPATH, "//i[@class='fcc fcc-flower']")
        self.webapp_login = (By.XPATH, "(//div[@class='js-restore-as-item appicon appicon-restore-as'])")
        self.search_user_webapps = (By.XPATH, "//input[@placeholder='Filter workers']")
        self.search_button_webapps = (By.XPATH, "//button/i[contains(@class,'search')]")
        self.login_as_username = "//h3/b[.='{}']"
        self.webapp_login_confirmation = (By.ID, 'js-confirmation-confirm')
        self.webapp_working_as = (By.XPATH, "//span[contains(.,'Working as')]//b")
        self.form_names = (By.XPATH, "//h3[text()]")
        self.list_is_empty = "//div[contains(text(), '{}')]"
        # Pagination
        self.last_page = (By.XPATH, "(//a[contains(@aria-label, 'Page')])[last()]")
        self.next_page = (By.XPATH, "//a[contains(@aria-label, 'Next')]")
        self.prev_page = (By.XPATH, "//a[contains(@aria-label, 'Previous')]")
        self.pagination_select = (By.XPATH, "//select[contains(@class,'per-page-limit')]")
        self.go_to_page_textarea = (By.XPATH, "//input[@id='goText']")
        self.go_button = (By.ID, "pagination-go-button")
        self.selected_page = "//li[contains(@class,'js-page active')]/a[.='{}']"
        self.value_in_data_preview = "//td[@title='{}']"
        self.data_preview = (By.XPATH, "//span[@class='debugger-title']")
        self.single_row_table = "//thead[1][.//th[{}][.='{}']]//following-sibling::tbody[1]/tr[1]/td[{}][contains(.,'{}')]"
        self.data_preview_home_details = (By.XPATH, "//table//span[contains(.,'Home Address Details')]")
        self.sidebar_open_app_preview = (By.XPATH, "//div[@class='preview-toggler js-preview-toggle']")
        self.iframe_app_preview = (By.XPATH, "//iframe[@class='preview-phone-window']")
        self.app_preview_model = (By.XPATH, "//div[@class='preview-phone-container']")

        self.async_restore_error = (By.XPATH, "//div[contains(@class,'alert-danger') and contains(.,'Asynchronous restore')]/button[contains(@class,'close')]")
        self.error_message = (By.XPATH, "//div[contains(@class,'alert-danger')]/button[contains(@class,'close')]")
        self.alert_close_button = (By.XPATH, "//button[@data-bs-dismiss='alert']")
        self.alert_close_text = (By.XPATH, "//button[@data-bs-dismiss='alert']//parent::div[contains(@class,'alert-dismiss')]")
        self.perform_search_message = (By.XPATH, "//*[contains(text(),'Please perform a search')]")
        self.lock_error_banner = (By.XPATH, "//*[contains(text(),'Another process prevented us from servicing your request')]")
        self.lock_error_banner_close = (By.XPATH, "//*[contains(text(),'Another process prevented us from servicing your request')]"
                                                  "/ancestor-or-self::div[contains(@class,'alert')][1]//button[@data-bs-dismiss='alert']")

    def is_staging(self):
        return 'staging' in self.settings['url']

    def close_lock_error_banners(self):
        for button in self.driver.find_elements(*self.lock_error_banner_close):
            try:
                self.driver.execute_script("arguments[0].click();", button)
            except Exception:
                pass
        time.sleep(1)

    def retry_search_on_staging(self, search_url=None, saved_fields=None, attempts=4):
        # Staging only: while an earlier request for the same user (often a slow form submit) is still
        # running, HQ rejects the search with "Another process prevented us from servicing your request"
        # and the list keeps saying "Please perform a search". Clear the banner, back off, search again.
        for attempt in range(1, attempts + 1):
            if not self.search_blocked(search_url):
                return
            if saved_fields is None:
                saved_fields = self.save_search_fields()
            if self.left_search_screen(search_url):
                # The lock error can also send Web Apps back to the menu, where there is no Search button.
                print("Lock error sent Web Apps back to the menu, going back to the search screen")
                break
            print(f"Search did not run (lock error: {self.is_displayed(self.lock_error_banner)}), "
                  f"clicking Search again, attempt {attempt}")
            self.close_lock_error_banners()
            time.sleep(30 * attempt)
            self.scroll_to_element(self.submit_on_case_search_page)
            self.wait_to_click(self.submit_on_case_search_page)
            time.sleep(10)
            self.wait_after_interaction(150)
        if saved_fields is not None and self.search_blocked(search_url):
            self.reload_and_search_again(saved_fields, search_url)
            # Fail here rather than let a test continue as if the search had run (a "not displayed" check
            # would otherwise pass on the "Please perform a search" screen).
            assert not self.search_blocked(search_url), "Search still blocked on staging after retries and reloads"

    def search_blocked(self, search_url=None):
        return (self.is_displayed(self.lock_error_banner) or self.is_displayed(self.perform_search_message)
                or self.left_search_screen(search_url))

    def left_search_screen(self, search_url):
        # True when the session has lost selections it had on the search screen (e.g. back at the menu).
        if not search_url:
            return False
        before = self.session_selections(search_url)
        return self.session_selections(self.driver.current_url)[:len(before)] != before

    def save_search_fields(self):
        # Values currently entered in the search form, so they can be entered again after a page reload.
        # Fields are kept by id and by position, since not every field (e.g. select2 lists) has an id.
        return self.driver.execute_script(
            "const fields = [];"
            "document.querySelectorAll('.query-field').forEach((el, i) => {"
            "  if (el.tagName === 'SELECT') {"
            "    fields.push({index: i, id: el.id || '',"
            "                 select: Array.from(el.selectedOptions).map(o => o.value).filter(v => v)});"
            "  } else { fields.push({index: i, id: el.id || '', value: el.value || ''}); }"
            "});"
            "const blanks = Array.from(document.querySelectorAll('.search-for-blank[id]'))"
            "  .filter(el => el.checked).map(el => el.id);"
            "return {fields: fields, blanks: blanks};")

    def reload_and_search_again(self, saved, search_url=None, reloads=3):
        # Staging only: when HQ keeps rejecting the search with the lock error, clicking Search again on the
        # same page does not help. Reload the page (the search screen, if the error left it), enter the same
        # values again and search. Fail if that never works: returning here would let a "not displayed" check pass
        # on a blank page, or on a search that ran without the test's values.
        assert saved['fields'], "Search values were not saved before the lock error, cannot search again on staging"
        problem = ""
        for attempt in range(1, reloads + 1):
            print(f"Recovering from lock error by reloading the page and searching again, reload {attempt}")
            time.sleep(60 * attempt)
            if search_url and self.driver.current_url != search_url:
                self.driver.get(search_url)
            self.driver.refresh()
            time.sleep(10)
            self.wait_after_interaction(150)
            if not self.is_present_and_displayed(self.submit_on_case_search_page, 120):
                # The lock error can still be held when the page reloads, leaving only its banner on a blank
                # page. Wait longer and reload again rather than give up.
                print(f"Search form not shown after reload {attempt} (lock error: "
                      f"{self.is_displayed(self.lock_error_banner)}), trying again")
                self.close_lock_error_banners()
                problem = "the search form was not shown"
                continue
            self.close_lock_error_banners()
            not_restored = self.restore_search_fields(saved)
            if not_restored:
                problem = "search values could not be entered again: " + "; ".join(not_restored)
                print(f"Reload {attempt}: {problem}")
                continue
            self.scroll_to_element(self.submit_on_case_search_page)
            self.wait_to_click(self.submit_on_case_search_page)
            time.sleep(10)
            self.wait_after_interaction(150)
            if not self.search_blocked(search_url):
                print("Recovered from lock error by reloading")
                return
            problem = "the search was still blocked"
        raise AssertionError(f"Search could not be redone on staging after {reloads} reloads: {problem}")

    def restore_search_fields(self, saved, passes=2):
        # Enters the saved values and reads them back. Returns what is still different, empty when all match.
        # A second pass covers values dropped by a slow form refresh and dropdowns filled by another field.
        not_restored = []
        for _ in range(passes):
            self.enter_search_fields(saved)
            time.sleep(5)
            self.wait_after_interaction(60)
            not_restored = self.search_fields_not_restored(saved)
            if not not_restored:
                break
        return not_restored

    def find_search_field(self, field):
        elements = self.driver.find_elements(By.ID, field['id']) if field['id'] else []
        if not elements:
            elements = self.driver.find_elements(By.CSS_SELECTOR, ".query-field")[field['index']:]
        return elements[0] if elements else None

    def search_fields_not_restored(self, saved):
        different = []
        for field in saved['fields']:
            name = field['id'] or f"field {field['index']}"
            element = self.find_search_field(field)
            if element is None:
                different.append(f"{name} is missing")
            elif 'select' in field:
                current = self.driver.execute_script(
                    "return Array.from(arguments[0].selectedOptions || []).map(o => o.value).filter(v => v);", element)
                if sorted(current) != sorted(field['select']):
                    different.append(f"{name} is {current}, expected {field['select']}")
            else:
                current = element.get_attribute('value') or ''
                if current.strip() != field['value'].strip():
                    different.append(f"{name} is '{current}', expected '{field['value']}'")
        for blank_id in saved['blanks']:
            elements = self.driver.find_elements(By.ID, blank_id)
            if not elements or not elements[0].is_selected():
                different.append(f"include blanks {blank_id} is not ticked")
        return different

    def enter_search_fields(self, saved):
        for field in saved['fields']:
            element = self.find_search_field(field)
            if element is None:
                continue  # reported by search_fields_not_restored
            name = field['id'] or f"field {field['index']}"
            try:
                if 'select' in field:
                    current = self.driver.execute_script(
                        "return Array.from(arguments[0].selectedOptions).map(o => o.value).filter(v => v);",
                        element)
                    if sorted(current) == sorted(field['select']):
                        continue
                    # select2 hides the real <select>, so set it in the page and tell the page it changed.
                    self.driver.execute_script(
                        "const el = arguments[0], values = arguments[1];"
                        "Array.from(el.options).forEach(o => { o.selected = values.includes(o.value); });"
                        "if (window.jQuery) { window.jQuery(el).trigger('change'); }"
                        "else { el.dispatchEvent(new Event('change', {bubbles: true})); }",
                        element, field['select'])
                    print(f"Entered {name} again: {field['select']}")
                elif (element.get_attribute('value') or '') != field['value']:
                    try:
                        element.send_keys(Keys.CONTROL + "a")
                        element.send_keys(Keys.DELETE)
                        if field['value']:
                            element.send_keys(field['value'])
                        element.send_keys(Keys.TAB)
                    except Exception:
                        self.driver.execute_script(
                            "arguments[0].value = arguments[1];"
                            "arguments[0].dispatchEvent(new Event('input', {bubbles: true}));"
                            "arguments[0].dispatchEvent(new Event('change', {bubbles: true}));",
                            element, field['value'])
                    print(f"Entered {name} again: '{field['value']}'")
                else:
                    continue
                self.wait_after_interaction(60)
            except Exception as e:
                print(f"Could not enter {name} again: {e}")
        for blank_id in saved['blanks']:
            elements = self.driver.find_elements(By.ID, blank_id)
            if elements and not elements[0].is_selected():
                self.driver.execute_script("arguments[0].click();", elements[0])
                self.wait_after_interaction(60)

    def open_app(self, app_name):
        if self.is_present_and_displayed(self.error_message, 5):
            self.js_click(self.error_message)
            print("Error message was present")
        if self.is_present_and_displayed(self.webapps_home, 10):
            self.wait_to_click(self.webapps_home)
            print("Clicked on home link")
        else:
            self.get_url(self.settings['url'])
            print("Opening home url again")
            self.wait_after_interaction(10)
        self.application = self.get_element(self.app_name_format, app_name)
        self.application_header = self.get_element(self.app_header_format, app_name)
        try:
            self.wait_for_element(self.application, 200)
            self.scroll_to_element(self.application)
            self.js_click(self.application)
            time.sleep(0.5)
            self.wait_after_interaction(timeout=50)
            self.wait_for_element(self.application_header, timeout=100)
        except Exception:
            if self.is_staging():
                self.open_app_again_on_staging(app_name)
                return
            if self.is_present_and_displayed(self.error_message, 5):
                self.js_click(self.error_message)
                print("Error message was present")
            time.sleep(4)
            self.wait_for_element(self.application, 200)
            self.scroll_to_element(self.application)
            self.js_click(self.application)
            time.sleep(0.5)
            self.wait_after_interaction(timeout=50)
            self.wait_for_element(self.application_header, timeout=100)

    def open_app_again_on_staging(self, app_name, attempts=3):
        # Staging only: another request for the same user (tests run side by side) can reject opening the app
        # with "Another process prevented us from servicing your request". Close the banner, back off and open
        # the app again. The app counts as open when its title or its breadcrumb shows.
        app_breadcrumb = (By.XPATH, "(//li[contains(@class,'breadcrumb')])[last()][contains(.,'{}')]".format(app_name))
        for attempt in range(1, attempts + 1):
            print(f"App '{app_name}' not open (lock error: {self.is_displayed(self.lock_error_banner)}), "
                  f"opening it again, attempt {attempt}")
            self.close_lock_error_banners()
            if self.is_present_and_displayed(self.error_message, 5):
                self.js_click(self.error_message)
            if self.is_present_and_displayed(self.application_header, 5) or self.is_present_and_displayed(app_breadcrumb, 5):
                print(f"App '{app_name}' is open")
                return
            time.sleep(30 * attempt)
            if not self.is_present_and_displayed(self.application, 10):
                if self.is_present_and_displayed(self.webapps_home, 10):
                    self.wait_to_click(self.webapps_home)
                else:
                    self.get_url(self.settings['url'])
                self.wait_after_interaction(50)
            self.wait_for_element(self.application, 200)
            self.scroll_to_element(self.application)
            self.js_click(self.application)
            time.sleep(0.5)
            self.wait_after_interaction(timeout=50)
            if self.is_present_and_displayed(self.application_header, 100) or self.is_present_and_displayed(app_breadcrumb, 10):
                print(f"App '{app_name}' is open")
                return
        assert False, f"App '{app_name}' did not open on staging after {attempts} attempts"

    def open_menu_again_on_staging(self, menu_name, assertion, menu_list_url, attempts=3):
        # Staging only: the lock error can also reject opening a menu and leave Web Apps on the app's menu list.
        # Close the banner, back off and click the menu again. If the error left a page without the menu (e.g. a
        # blank page or the app list), open the page the menu was on first.
        menu_page = (By.XPATH, self.current_page.format(menu_name))
        for attempt in range(1, attempts + 1):
            print(f"Menu '{menu_name}' not open (lock error: {self.is_displayed(self.lock_error_banner)}), "
                  f"opening it again, attempt {attempt}")
            self.close_lock_error_banners()
            if self.is_present_and_displayed(self.error_message, 5):
                self.js_click(self.error_message)
            if self.is_present_and_displayed(menu_page, 5):
                print(f"Menu '{menu_name}' is open")
                return
            time.sleep(30 * attempt)
            if not self.is_present_and_displayed(self.caselist_menu, 60):
                print(f"Menu '{menu_name}' not shown, opening the page it was on again")
                self.driver.get(menu_list_url)
                self.driver.refresh()
                time.sleep(10)
                self.wait_after_interaction(150)
                if not self.is_present_and_displayed(self.caselist_menu, 100):
                    continue
            self.scroll_to_element(self.caselist_menu)
            self.js_click(self.caselist_menu)
            time.sleep(0.5)
            self.wait_after_interaction(timeout=50)
            if assertion == 'No' or self.is_present_and_displayed(menu_page, 60):
                print(f"Menu '{menu_name}' is open")
                return
        assert False, f"Menu '{menu_name}' did not open on staging after {attempts} attempts"

    def navigate_to_breadcrumb(self, breadcrumb_value):
        self.link = (By.XPATH, self.breadcrumb_format.format(breadcrumb_value, breadcrumb_value))
        self.wait_for_element(self.link)
        self.js_click(self.link)
        time.sleep(0.5)
        self.wait_after_interaction(100)
        self.wait_for_element((By.XPATH, self.current_page.format(breadcrumb_value)), timeout=60)

    def open_menu(self, menu_name, assertion='Yes'):
        self.caselist_menu = self.get_element(self.menu_name_format, menu_name)
        self.caselist_header = self.get_element(self.menu_name_header_format, menu_name)
        menu_list_url = self.driver.current_url if self.is_staging() else None
        try:
            time.sleep(3)
            self.wait_for_element(self.caselist_menu)
            self.scroll_to_element(self.caselist_menu)
            self.js_click(self.caselist_menu)
            time.sleep(0.5)
            self.wait_after_interaction(timeout=50)
            if assertion == 'No':
                print("No assertion needed")
            else:
                self.wait_for_element((By.XPATH, self.current_page.format(menu_name)), timeout=60)
                self.wait_for_element(self.caselist_header)
        except Exception:
            if self.is_present_and_displayed(self.error_message, 5):
                self.js_click(self.error_message)
                print("Error message was present")
            time.sleep(4)
            last_breadcrumb = (By.XPATH, "(//li[contains(@class,'breadcrumb')])[last()][contains(.,'{}')]".format(menu_name))
            if self.is_staging() and not self.is_present(self.caselist_menu) and self.is_present(last_breadcrumb):
                # Staging: the app can reopen straight into this menu, so there is no menu tile to click.
                print(f"Menu '{menu_name}' already open")
                return
            if self.is_staging():
                self.open_menu_again_on_staging(menu_name, assertion, menu_list_url)
                time.sleep(3)
                return
            self.wait_for_element(self.caselist_menu)
            self.scroll_to_element(self.caselist_menu)
            self.js_click(self.caselist_menu)
            time.sleep(0.5)
            self.wait_after_interaction(timeout=50)
            if assertion == 'No':
                print("No assertion needed")
            else:
                self.wait_for_element((By.XPATH, self.current_page.format(menu_name)), timeout=60)
                self.wait_for_element(self.caselist_header)
        time.sleep(3)

    def open_form(self, form_name):
        if self.is_present_and_displayed(self.error_message, 5):
            self.js_click(self.error_message)
            print("Error message was present")
        self.form_header = self.get_element(self.form_name_header_format, form_name)
        if self.is_staging():
            # Staging: claiming the case and loading an auto-advanced form can take over a minute.
            # Wait for either the form itself (h1) or the form list entry (h3) before deciding which one we are on.
            either = (By.XPATH, self.form_name_header_format.format(form_name) + " | " + self.form_name_format.format(form_name))
            self.is_present_and_displayed(either, 120)
        if self.is_present_and_displayed(self.form_header):
            print("Auto advance enabled")
        else:
            self.form_name = self.get_element(self.form_name_format, form_name)
            try:
                self.wait_for_element(self.form_name, timeout=20)
                self.scroll_to_element(self.form_name)
                self.js_click(self.form_name)
                time.sleep(0.5)
                self.wait_after_interaction(timeout=50)
                if self.is_staging():
                    # Staging: the form can take minutes to load; its header counts as loaded too.
                    loaded = (By.XPATH, self.current_page.format(form_name) + " | "
                              + self.form_name_header_format.format(form_name))
                    if self.is_present_and_displayed(loaded, 240):
                        return
                self.wait_for_element((By.XPATH, self.current_page.format(form_name)), timeout=100)
            except Exception:
                if self.is_staging() and self.is_present_and_displayed(self.form_header, 5):
                    print("Form loaded late")
                    return
                if self.is_present_and_displayed(self.error_message, 5):
                    self.js_click(self.error_message)
                    print("Error message was present")
                time.sleep(4)
                self.wait_for_element(self.form_name, timeout=20)
                self.scroll_to_element(self.form_name)
                self.js_click(self.form_name)
                time.sleep(0.5)
                self.wait_after_interaction(timeout=50)
                self.wait_for_element((By.XPATH, self.current_page.format(form_name)), timeout=100)

    def search_all_cases(self):
        self.wait_after_interaction(timeout=120)
        self.scroll_to_element(self.search_all_cases_button)
        self.wait_to_click(self.search_all_cases_button)
        self.wait_after_interaction(timeout=50)

    def search_again_cases(self):
        if self.is_staging() and not self.is_present(self.search_again_button) \
                and self.is_present_and_displayed(self.clear_case_search_page, 10):
            # Staging app uses split screen: the search form stays beside the results, there is no Search Again.
            print("Split screen search form already open, no Search Again needed")
            return
        self.scroll_to_bottom()
        self.wait_for_element(self.search_again_button)
        self.js_click(self.search_again_button)

    def clear_selections_on_case_search_page(self):
        if self.is_present_and_displayed(self.error_message, 10):
            print("Error present")
            self.wait_to_click(self.error_message)
            time.sleep(3)
        else:
            print("No banners present")
        if self.is_staging() and not self.is_present_and_displayed(self.clear_case_search_page, 60) \
                and self.is_present_and_displayed(self.search_all_cases_button, 5):
            # Staging: the Search All Cases click sometimes doesn't open the search form; click it once more.
            print("Search form not open, clicking Search All Cases again")
            self.search_all_cases()
        self.wait_for_element(self.clear_case_search_page)
        if self.is_staging():
            # Remember the search screen: a lock error while values are being entered can leave the menu.
            self.search_screen_url = self.driver.current_url
        self.scroll_to_element(self.clear_case_search_page)
        self.js_click(self.clear_case_search_page)
        time.sleep(0.5)

    def search_button_on_case_search_page(self, enter_key=None, case_list=None, expect_results=True):
        # expect_results=False is for searches the form is meant to refuse (required fields, validations):
        # "Please perform a search" is then the expected result, so the staging retry must not run.
        search_url = saved_fields = None
        if self.is_staging():
            # Keep the search screen and its values in case a lock error sends Web Apps back to the menu.
            search_url = self.driver.current_url
            remembered = getattr(self, 'search_screen_url', None)
            if remembered and len(self.session_selections(remembered)) > len(self.session_selections(search_url)):
                print("Web Apps already left the search screen before Search, using the remembered one")
                search_url = remembered
            saved_fields = self.save_search_fields()
        if enter_key == YES:
            ActionChains(self.driver).send_keys(Keys.ENTER).perform()
            # self.send_keys(self.submit_on_case_search_page, Keys.ENTER)
        else:
            self.scroll_to_element(self.submit_on_case_search_page)
            self.wait_to_click(self.submit_on_case_search_page)
            time.sleep(10)
        self.wait_after_interaction(150)
        if self.is_staging() and expect_results:
            self.retry_search_on_staging(search_url, saved_fields)
        if case_list is not None:
            self.is_visible_and_displayed(self.case_list, timeout=100)
        else:
            print("Case List is not displayed")

    def clear_and_search_all_cases_on_case_search_page(self):
        self.clear_selections_on_case_search_page()
        self.search_button_on_case_search_page()

    def omni_search(self, case_name, displayed=YES):
        if self.is_displayed(self.omni_search_input):
            self.wait_to_clear_and_send_keys(self.omni_search_input, case_name)
            self.wait_for_element(self.omni_search_button)
            self.js_click(self.omni_search_button)
            time.sleep(3)
            self.wait_after_interaction()
        else:
            print("Split Screen Case Search enabled")
        self.case = self.get_element(self.case_name_format, case_name)
        found = self.is_displayed(self.case)
        if not found and self.is_displayed(self.last_page):
            # No search box (split screen): check every page. Stop early only once the case is found.
            if self.is_staging():
                found = self.find_case_on_next_pages_on_staging()
            else:
                total_pages = int(self.get_attribute(self.last_page, "data-id")) - 1
                for page in range(total_pages):
                    self.wait_to_click(self.next_page)
                    time.sleep(5)
                    self.wait_after_interaction(100)
                    found = self.is_displayed(self.case)
                    if found:
                        break
        if displayed == YES:
            assert found, f"Case '{case_name}' is not in the case list"
        elif displayed == NO:
            assert not found, f"Case '{case_name}' should not be in the case list"
        return case_name

    def case_list_pages(self):
        # (current page, last page) of the case list, counted from 0 like the pager's data-id.
        # (None, None) when no pager is shown. The Last Page link has no label once the last page is open.
        current, last = self.driver.execute_script(
            "const active = document.querySelector('li.js-page.active');"
            "const last = document.querySelector('a[aria-label=\"Last Page\"]');"
            "return [active ? active.dataset.id : null, last ? last.dataset.id : null];")
        if current is None:
            return None, None
        return int(current), int(last if last is not None else current)

    def find_case_on_next_pages_on_staging(self):
        # Checks every page after the open one, the last page included.
        current, last = self.case_list_pages()
        assert current is not None, "Case list pages could not be read on staging"
        for page in range(current + 1, last + 1):
            self.open_case_list_page_on_staging(page)
            if self.is_displayed(self.case):
                return True
        return False

    def open_case_list_page_on_staging(self, page, attempts=4):
        # Staging only: the lock error can reject a Next click. Go by the page the list really shows, not by the
        # banner, since the list can also move on with the banner still there. Fail if the page never opens.
        rejected = 0
        page_url = self.driver.current_url
        while True:
            current = self.case_list_pages()[0]
            if current == page:
                return
            if current is not None and current < page and not self.is_displayed(self.lock_error_banner):
                page_url = self.driver.current_url
                self.wait_to_click(self.next_page)
                self.wait_after_interaction(100)
                for _ in range(30):
                    if self.case_list_pages()[0] not in (current, None):
                        break
                    if self.is_displayed(self.lock_error_banner):
                        break
                    time.sleep(1)
                if self.case_list_pages()[0] not in (current, None):
                    continue
            rejected += 1
            assert rejected <= attempts, f"Case list page {page + 1} did not open on staging after {attempts} attempts"
            print(f"Case list page {page + 1} not open (lock error: {self.is_displayed(self.lock_error_banner)}), "
                  f"trying again, attempt {rejected}")
            self.close_lock_error_banners()
            time.sleep(30)
            if self.left_search_screen(page_url) or self.case_list_pages()[0] is None:
                # The lock error can also send Web Apps back to the menu: open the same page again.
                print("Lock error left the case list, opening the same page again")
                self.driver.get(page_url)
                self.driver.refresh()
                time.sleep(10)
                self.wait_after_interaction(150)

    def select_case(self, case_name):
        time.sleep(0.5)
        self.case = self.get_element(self.case_name_format, case_name)
        self.scroll_to_element(self.case)
        self.wait_for_element(self.case, 60)
        self.js_click(self.case)

    def select_first_case_on_list(self):
        self.case_name_first = self.get_text(self.first_case_on_list)
        self.wait_for_element(self.first_case_on_list)
        self.js_click(self.first_case_on_list)
        return self.case_name_first

    def select_first_case_on_list_and_continue(self):
        self.select_first_case_on_list()
        self.continue_to_forms()
        return self.case_name_first

    def continue_to_forms(self):
        self.wait_for_element(self.continue_button, 100)
        time.sleep(2)
        self.js_click(self.continue_button)
        time.sleep(5)
        self.wait_after_interaction(30)

    def select_case_and_continue(self, case_name):
        self.select_case(case_name)
        url_before = self.driver.current_url
        self.continue_to_forms()
        self.wait_after_interaction(timeout=50)
        if self.is_staging():
            self.recover_case_forms_on_staging(case_name, url_before)
        self.wait_for_element(self.content_container, timeout=30)
        form_names = self.find_elements_texts(self.form_names)
        return form_names

    def session_selections(self, url):
        try:
            return json.loads(unquote(url.split('#', 1)[1])).get('selections') or []
        except Exception:
            return []

    def recover_case_forms_on_staging(self, case_name, url_before, timeout=120):
        # Staging only: if a lock error rejects the request after Continue, Web Apps falls back to the
        # app home screen instead of the selected case's forms. Reload the case's forms page in that case.
        case_breadcrumb = (By.XPATH, "//li[contains(@class,'breadcrumb')][contains(.,'{}')]".format(case_name))
        if self.is_present_and_displayed(case_breadcrumb, timeout):
            return
        if len(self.driver.find_elements(By.XPATH, "//li[contains(@class,'breadcrumb')]")) > 2:
            return  # not on the app home screen (Home > app), so nothing to recover
        forms_url = self.driver.current_url
        if len(self.session_selections(forms_url)) <= len(self.session_selections(url_before)):
            print(f"Forms for '{case_name}' not shown and the case is not in the URL, cannot recover")
            return
        print(f"Forms for '{case_name}' not shown (lock error: {self.is_displayed(self.lock_error_banner)}), "
              f"reloading the case's forms page")
        self.close_lock_error_banners()
        time.sleep(30)
        self.driver.get(forms_url)
        self.driver.refresh()
        time.sleep(10)
        self.wait_after_interaction(150)
        if self.is_present_and_displayed(case_breadcrumb, timeout):
            print("Recovered the case's forms page by reloading")

    def async_restore_resubmit(self):
        print("Asynchronous restore error present")
        self.scroll_to_element(self.async_restore_error)
        time.sleep(0.5)
        self.js_click(self.async_restore_error)
        time.sleep(10)
        self.scroll_to_element(self.form_submit)
        print("clicking on the submit button again")
        time.sleep(0.5)
        self.js_click(self.form_submit)
        self.wait_after_interaction()
        print("resubmitted form")


    def submit_the_form(self, success_timeout=20):
        time.sleep(1)
        # self.wait_for_element(self.form_submit)
        print("clicking on the submit button")
        self.wait_to_click(self.form_submit)
        print("clicked the submit button")
        url=self.get_current_url()
        if 'staging' in url:
            self.wait_after_interaction(timeout=120)
            time.sleep(5)
            # Staging submits (form linking, multi-select) can stay on "Submitting..." for over 3 minutes
            # before the success banner shows, so wait up to 6 minutes for it.
            self.wait_for_element(self.alert_close_button, 360)
        else:
            self.wait_after_interaction(timeout=60)
            time.sleep(5)
            self.wait_for_element(self.alert_close_button, 70)
        if self.is_present(self.form_submit):
            if self.is_present(self.async_restore_error):
                print("Form not submitted successfully. Need Resubmission")
                self.scroll_to_top()
                self.async_restore_resubmit()
            elif self.is_present(self.form_submission_successful):
                print("form submitted successfully")
        else:
            print("form submitted successfully")
        time.sleep(0.5)
        try:
            self.wait_for_element(self.form_submission_successful, timeout=success_timeout)
            assert self.is_present(self.form_submission_successful)
        except AssertionError:
            if self.is_displayed(self.form_500_error):
                time.sleep(1)
                self.wait_after_interaction()
                self.wait_for_element(self.form_submit)
                self.wait_to_click(self.form_submit)
                self.wait_for_element(self.form_submission_successful, timeout=success_timeout)
                assert self.is_present(self.form_submission_successful)
            else:
                raise AssertionError
        time.sleep(0.5)

    def select_user(self, username):
        self.login_as_user = self.get_element(self.login_as_username, username)
        self.wait_for_element(self.login_as_user)
        self.js_click(self.login_as_user)
        self.wait_for_element(self.webapp_login_confirmation)
        self.js_click(self.webapp_login_confirmation)
        time.sleep(0.5)
        self.wait_for_element(self.webapp_working_as, 50)
        loggedin_user = self.get_text(self.webapp_working_as)
        print("Logged in User: ", loggedin_user)
        print("User provided: ", username)
        assert loggedin_user == username

    def login_as(self, username):
        url = str(self.settings['url']).replace('#apps', '#restore_as')
        print(url)
        # url = self.get_current_url()
        # if url not in self.settings['url']:
        #     self.driver.get(self.settings['url'])
        #     time.sleep(0.5)
        # else:
        #     self.wait_to_click(self.webapps_home)
        #     time.sleep(0.5)
        self.get_url(self.settings['url'])
        self.wait_after_interaction(20)
        loggedin_user = None
        if self.is_present(self.webapp_working_as):
            loggedin_user = self.get_text(self.webapp_working_as)
            print("Logged in User: ", loggedin_user)
        if loggedin_user == username:
            print("User already logged in")
        else:
            try:
                self.wait_for_element(self.webapp_login)
                self.scroll_to_element(self.webapp_login)
                self.js_click(self.webapp_login)
            except NoSuchElementException:
                self.wait_to_click(self.webapps_home)
                self.wait_for_element(self.webapp_login)
                self.js_click(self.webapp_login)
            time.sleep(0.5)
            self.wait_for_element(self.search_user_webapps, timeout=40)
            self.send_keys(self.search_user_webapps, username)
            self.wait_for_element(self.search_button_webapps)
            self.js_click(self.search_button_webapps)
            self.select_user(username)
        return username

    def answer_question(self, question_label, input_type, input_value):
        self.answer_locator = (By.XPATH, self.answer_format.format(question_label, input_type))
        self.wait_to_clear_and_send_keys(self.answer_locator, input_value)

    def answer_repeated_questions(self, question_label, input_type, input_value):
        answer_locator = (By.XPATH, self.answer_format.format(question_label, input_type))
        elements = self.driver.find_elements(*answer_locator)
        for position in range(1, len(elements) + 1):
            per_answer_locator = (By.XPATH, self.per_answer_format.format(question_label, input_type, position))
            self.scroll_to_element(per_answer_locator)

            self.clear(per_answer_locator)
            self.send_keys(per_answer_locator, input_value+Keys.TAB)

            print(str(per_answer_locator), input_value)

    def open_domain(self, current_url, domain_name):
        env = "staging" if "staging" in current_url else "www"
        self.driver.get(f"https://{env}.commcarehq.org/a/{domain_name}/cloudcare/apps/v2/#apps")
        user_menu_url = f"https://{env}.commcarehq.org/a/casesearch/settings/users/commcare/"
        return user_menu_url

    def change_page_number(self, page_number):
        try:
            self.select_by_value(self.pagination_select, page_number)
            time.sleep(10)
            self.wait_after_interaction(60)
        except:
            print("No Page Limit Dropdown present")

    def switch_bw_pages(self):
        self.wait_to_click(self.next_page)
        time.sleep(1)
        self.wait_for_element(self.prev_page)
        self.js_click(self.prev_page)
        time.sleep(1)
        # self.wait_after_interaction()

    def go_to_page(self, page_number):
        self.scroll_to_element(self.go_to_page_textarea)
        self.send_keys(self.go_to_page_textarea, page_number)
        self.wait_to_click(self.go_button)
        self.wait_for_element((By.XPATH, self.selected_page.format(page_number)))
        print("Selected page: ", page_number)


    def open_data_preview(self):
        self.wait_to_click(self.data_preview)
        time.sleep(5)
        self.wait_for_element(self.data_preview_home_details, 40)

    def present_in_data_preview(self, value):
        value_in_data_preview = self.get_element(self.value_in_data_preview, value)
        self.scroll_to_element(value_in_data_preview)
        assert self.is_present(value_in_data_preview)

    def check_case_list_is_empty(self, empty_message):
        list_is_empty_message = self.get_element(self.list_is_empty, empty_message)
        assert self.is_displayed(list_is_empty_message)

    def check_form_table_values(self, table):
        for index, header in enumerate(table["headers"]):
            row_value = table["body"][header]
            self.is_visible_and_displayed((By.XPATH,self.single_row_table.format(index+1, header,index+1, row_value)))

    def logout_webapps(self, url):
        login = LoginPage(self.driver, self.settings['db'])
        self.get_url(url)
        login.logout()

    def login_webapps(self, user, password, link):
        login = LoginPage(self.driver, self.settings['db'])
        login.login(user, password)
        self.get_url(link)

    def bha_login_as(self, username, password, url, db):
        self.logout_webapps(db)
        time.sleep(5)
        self.login_webapps(username, password, url)

    def sync_app(self):
        url = self.get_current_url()
        if url not in self.settings['url']:
            self.get_url(self.settings['url'])
            time.sleep(0.5)
        else:
            self.wait_to_click(self.webapps_home)
            time.sleep(0.5)
        self.wait_for_element(self.setting_button)
        if self.is_present(self.sync):
            print("Sync button present in home page")
            self.wait_to_click(self.sync)
            self.wait_after_interaction(200)
            if self.is_present_and_displayed(self.sync_success_message, 120):
                print("Sync is successful!")
            else:
                print("Sync Success message is not displayed")            
        else:
            print("Sync button not present in home page")
            self.js_click(self.setting_button)
            self.wait_for_element(self.sync_button)
            self.js_click(self.sync_button)
            time.sleep(3)
            self.wait_after_interaction(200)
            self.wait_for_element(self.done_button)
            self.js_click(self.done_button)
        time.sleep(10)
        print("Sleeping for some time for the data to get updated")

