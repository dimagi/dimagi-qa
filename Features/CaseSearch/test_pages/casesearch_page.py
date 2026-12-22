import logging
import platform
import time

from dateutil.relativedelta import relativedelta
from datetime import datetime, timezone

from numpy import random
from selenium.webdriver import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By

from Features.CaseSearch.user_inputs.casesearch_user_inputs import CaseSearchUserInput
from common_utilities.selenium.base_page import BasePage
from Features.CaseSearch.constants import *

""""Contains test page elements and functions related to the Case Search functionality"""


class CaseSearchWorkflows(BasePage):

    def __init__(self, driver):
        super().__init__(driver)
        self.value_in_table_format = "//td[@class='module-case-list-column'][{}]"
        self.case_name_format = "//tr[.//td[contains(text(),'{}')]]"
        self.text_search_property_name_and_value_format = "//input[contains (@id, '{}') and @value='{}']"
        self.search_property_name_combobox = "(//label[contains(text(),'{}')])[1]"
        self.combobox_search_property_name_and_value_format = self.search_property_name_combobox + "//following::span[contains(text(),'{}')]"
        self.search_against_text_property_format = "//input[contains (@id, '{}')]"
        self.help_text_format = '//label[@for="{}"]//following::a[@data-bs-content="{}" or @data-content="{}"]'
        self.combox_select = "(//label[contains(text(), '{}')])[1]//following::select[contains(@class, 'query-field')][1]"
        self.combox_select2 = "(//label[contains(text(), '{}')])[1]//following::div/select[contains(@class, 'query-field')][1]"
        self.selected_dropdown_item = "(//label[contains(text(), '{}')])[1]//following::ul[1]/li[contains(@title,'{}')][./span[contains(@id,'{}')]]"
        self.search_for_address = "//*[contains(text(),'{}')]//following::input[contains(@aria-label,'Search')][1]"
        self.include_blanks = self.search_property_name_combobox + "//following::input[contains(@class,'search-for-blank')][1]"
        self.required_validation_on_top = "//div[contains(@class,'alert-danger')]//following::*[contains(text(),'{}')]"
        self.required_validation_per_property_text = self.search_against_text_property_format + "//following::div[contains (text(),'{}')][1]"
        self.required_validation_per_property_combox = self.search_property_name_combobox + "//following::div[contains (text(),'{}')][1]"
        self.required_validation_per_property_combox2 = self.search_property_name_combobox +"//parent::div//parent::*[contains(@class,'required')]"
        self.city_value_home = "//span[contains(@class,'webapp-markdown-output')][contains(text(), '{}')]"
        self.city_value_work = "//span[contains(@class,'webapp-markdown-output')][contains(text()[2], '{}')]"
        self.search_screen_title = "//h2[contains(text(), '{}')]"
        self.search_screen_title_sscs = "//h1[contains(text(), '{}')]"
        self.search_screen_subtitle = "//strong[contains(text(), '{}')]"
        self.date_selected = "(//*[contains(text(),'{}') or contains(@value,'{}')])[1]"
        self.dropdown_values = self.combox_select + "/option"
        self.menu_header = "//h1[contains(text(),'{}')]"
        self.menu_breadcrumb = "//li[contains(@class,'breadcrumb')][contains(text(),'{}') or ./a[contains(.,'{}')]]"
        self.webapps_home = (By.XPATH, "//i[@class='fcc fcc-flower']")
        self.case_detail_value = "//th[contains(text(), '{}')]//following-sibling::td[contains(text(), '{}')]"
        self.case_detail_tab = "//a[text()='{}']"
        self.close_case_detail_tab = (
            By.XPATH, "(//div[@id='case-detail-modal']//following:: button[contains(@class,'close')])[1]")
        self.search_bar = (By.XPATH, "//input[@id='searchText']")
        # Reports
        self.case_type_select = (By.ID, "report_filter_case_type")
        self.report_search = (By.ID, "report_filter_search_query")
        self.report_apply_filters = (By.ID, "apply-filters")
        self.commcare_case_claim_case = "//td[contains(text(), '{}')]"
        # Multi-select
        self.select_all_checkbox = (By.ID, "select-all-checkbox")
        self.case_names = (By.XPATH, "//td[contains(@class,'case-list-column')][3]")
        self.multi_select_continue = (By.XPATH, "(//button[contains(@class,'multi-select-continue-btn')])[1]")
        self.selected_case_names_on_forms = (By.XPATH, "//span[contains(@class,'webapp-markdown-output') and contains(@data-bind,'caption')]")
        self.song_label = "//span[contains(@class,'webapp-markdown-output')][.='song: by {}']"
        self.checkbox_xpath = "//label[contains (text(),'{}')][1]//following::input[@value='{}'][1]"
        self.search_property_checked = "//label[contains (text(),'{}')][1]//following::input[@value='{}' and @checked][1]"
        self.remove_combobox_selection = "//label[contains(text(),'{}')]//following::button[@aria-label='Remove all items'][1]"
        self.rating_answer = "//span[text()='Rating']/following::input[@value='{}'][1]"
        self.date_picker_close = (By.XPATH, "//div[contains(@class,'show')]//div[@data-action='close']/i")
        self.date_picker_clear = (By.XPATH, "//div[contains(@class,'show')]//div[@data-action='clear']/i")
        self.result_table = (By.XPATH, "(//div[@id='report-content']//table//tbody//td[1])[1]")
        self.report_content_id = (By.ID, "report-content")
        self.webform_section = (By.XPATH, "//section[contains(@id,'webforms')]")

        #add_new_song
        self.choose_radio_button = "//label[.//span[contains(.,'{}')]]//following-sibling::div//input[@value='{}']"
        self.text_area_field = "//label[.//span[contains(.,'{}')]]//following-sibling::div//textarea"
        self.date_input_field = "//label[.//span[contains(.,'{}')]]//following-sibling::div//input[@placeholder='M/D/YYYY']"
        self.search_input = (By.XPATH, "//input[@class='query form-control']")
        self.search_button = (By.XPATH, "//button[@class='btn btn-outline-primary search']")
        self.song_id = (By.XPATH, "//input[@inputmode='tel']")
        self.form = (By.XPATH, "//h3[contains(text(), 'Add Song')]")


    def fill_form(self):
        self.wait_to_click(self.form)
        self.wait_to_clear_and_send_keys((By.XPATH, self.text_area_field.format("Artist")),CaseSearchUserInput.artist_name)
        self.wait_to_clear_and_send_keys((By.XPATH, self.text_area_field.format("Name")), CaseSearchUserInput.new_song_name)
        self.wait_to_clear_and_send_keys((By.XPATH, self.text_area_field.format("Album")), CaseSearchUserInput.album_name)
        new_value = self.wait_to_get_text((By.XPATH, self.text_area_field.format("Name")))
        print(" song name " + new_value)
        try:
            favourite = random.choice(CaseSearchUserInput.favourite_value)
            self.wait_to_click((By.XPATH,self.choose_radio_button.format("Favourite",favourite)))
        except:
            print("question is not getting displayed")

        self.wait_to_clear_and_send_keys((By.XPATH, self.date_input_field.format("Song Release Date")),CaseSearchUserInput.date_12_30_2022_slash)
        self.wait_to_click((By.XPATH, self.choose_radio_button.format("Genre",CaseSearchUserInput.genre_value)))
        self.wait_to_clear_and_send_keys(self.song_id, CaseSearchUserInput.new_song_id)
        random_rating = random.choice(CaseSearchUserInput.rating_values)
        if self.on_staging() and random_rating == '1 stars':
            # Staging only: the Add Song form's lowest Rating, Energy and Mood option is "1 star", not "1 stars".
            random_rating = '1 star'
        self.click_form_radio("Rating", random_rating)
        self.click_form_radio("Energy", random_rating)
        self.click_form_radio("Mood", random_rating)
        self.click_form_radio("Song Origin Country", CaseSearchUserInput.country)
        self.click_form_radio("Song Origin City", CaseSearchUserInput.city)
        self.wait_to_click(self.search_input)
        self.wait_to_clear_and_send_keys(self.search_input,CaseSearchUserInput.location)
        self.wait_to_click(self.search_button)


    def click_form_radio(self, question, value, attempts=3):
        radio = (By.XPATH, self.choose_radio_button.format(question, value))
        if not self.on_staging():
            self.wait_to_click(radio)
            return
        # Staging only: a slow or lock-rejected form update can leave the next questions unrendered for a while.
        # Close any lock banner, move focus off the last field so the form updates again, and try once more.
        for attempt in range(1, attempts + 1):
            try:
                self.wait_to_click(radio, 30)
                return
            except Exception:
                if attempt == attempts:
                    raise
                print(f"{question} option '{value}' not shown yet, waiting for the form to update (attempt {attempt})")
                for button in self.driver.find_elements(By.XPATH, "//*[contains(text(),'Another process prevented us "
                                                                  "from servicing your request')]/ancestor-or-self::"
                                                                  "div[contains(@class,'alert')][1]"
                                                                  "//button[@data-bs-dismiss='alert']"):
                    try:
                        self.driver.execute_script("arguments[0].click();", button)
                    except Exception:
                        pass
                self.driver.execute_script("if (document.activeElement) { document.activeElement.blur(); }")
                time.sleep(15 * attempt)

    def check_values_on_caselist(self, row_num, expected_value, is_multi=NO, flag=None, timeout=30):
        self.value_in_table = self.get_element(self.value_in_table_format, row_num)
        self.wait_for_element(self.value_in_table, timeout)
        values_ = self.find_elements_texts(self.value_in_table)
        print(expected_value, values_)  # added for debugging
        if self.on_staging():
            values_ = self.recheck_values_on_staging(values_, expected_value, is_multi)
        if is_multi == YES:
            if all(item in values_ for item in expected_value) or any(item in values_ for item in expected_value):
                if flag is None or flag==True:
                    print("Expected values are present")
                    assert True
                else:
                    print("Values did not get selected right")
            else:
                print("Expected values are not present")
                assert False
        elif is_multi == NO:
            if expected_value in values_:
                if flag is None or flag==True:
                    print("Expected values are present")
                    assert True
                else:
                    print("Values did not get selected right")
            else:
                print("Expected values are not present")
                assert False

    def recheck_values_on_staging(self, values_, expected_value, is_multi, rereads=3):
        # Staging only: after a lock-error reload the split screen form can still be busy when the results are
        # read, so the list shows the unfiltered results from Clear. Read again after a wait, and if the values
        # are still missing click Search once more. The caller still fails if they never appear.
        def found(values):
            if is_multi == YES:
                return any(item in values for item in expected_value)
            return expected_value in values

        submit = (By.XPATH, "//button[@type='submit' and @id='query-submit-button']")
        for attempt in range(1, rereads + 2):
            if found(values_):
                return values_
            if attempt == rereads + 1:
                break
            if attempt == rereads and self.is_present_and_displayed(submit, 5):
                print("Expected values still not in the results, clicking Search again")
                self.js_click(submit)
            else:
                print(f"Expected values not in the results yet, reading them again (attempt {attempt})")
            time.sleep(20)
            self.wait_for_element(self.value_in_table, 60)
            values_ = self.find_elements_texts(self.value_in_table)
            print(expected_value, values_)
        return values_

    def check_default_values_displayed(self, search_property, default_value, search_format):
        time.sleep(2)
        if search_format == text:
            search_property = (
                By.XPATH, self.text_search_property_name_and_value_format.format(search_property, default_value))
        elif search_format == combobox:
            search_property = (
                By.XPATH, self.combobox_search_property_name_and_value_format.format(search_property, default_value))
        time.sleep(1)
        self.wait_for_element(search_property, 400)
        assert self.is_present(search_property), "Search " + default_value + " property not present"
        print("Search "+default_value+" property is present")

    def on_staging(self):
        return 'staging' in self.driver.current_url

    def check_search_fields_reset(self, text_property, combobox_property):
        # Staging only. HQ removed sticky search (WEBAPPS_STICKY_SEARCH flag) in
        # https://github.com/dimagi/commcare-hq/pull/37634, so after Back each field shows only its configured
        # default. Mood and Rating have no default, so the values entered before the search must be cleared.
        text_field = (By.XPATH, self.search_against_text_property_format.format(text_property))
        combobox_field = (By.XPATH, self.combox_select2.format(combobox_property))
        self.wait_for_element(text_field, 120)
        self.wait_for_element(combobox_field, 30)
        time.sleep(2)
        text_value = self.driver.find_element(*text_field).get_attribute("value") or ""
        combobox_values = self.driver.execute_script(
            "return Array.from(arguments[0].selectedOptions).map(o => o.value).filter(v => v);",
            self.driver.find_element(*combobox_field))
        print(f"After Back: {text_property} = '{text_value}', {combobox_property} = {combobox_values}")
        assert text_value.strip() == "", f"{text_property} kept '{text_value}' after Back, expected empty"
        assert not combobox_values, f"{combobox_property} kept {combobox_values} after Back, expected empty"

    def search_against_property(self, search_property, input_value, property_type, include_blanks=None):
        print("Providing value: ", input_value)
        time.sleep(5)
        if property_type == TEXT_INPUT:
            self.search_property = self.get_element(self.search_against_text_property_format, search_property)
            self.wait_for_element(self.search_property, 50)
            class_type = self.get_attribute(self.search_property, "class")
            self.scroll_to_element(self.search_property)
            self.wait_to_click(self.search_property)
            time.sleep(0.5)
            print("class type ", class_type)
            if "date" in class_type:
                if self.is_visible_and_displayed(self.date_picker_clear, 10):
                    self.click(self.date_picker_clear)
                time.sleep(1)
                self.send_keys(self.search_property, input_value+Keys.TAB)
                time.sleep(2)
                if self.is_present(self.date_picker_close):
                    self.click(self.date_picker_close)
                if self.on_staging():
                    self.retype_date_on_staging(input_value)
            else:
                self.send_keys(self.search_property, input_value + Keys.TAB)
                time.sleep(2)
            self.wait_after_interaction(40)
        elif property_type == COMBOBOX:
            self.combox_select_element = self.get_element(self.combox_select, search_property)
            self.wait_for_element(self.combox_select_element, 150)
            self.scroll_to_element(self.combox_select_element)
            time.sleep(1)
            already_selected = self.earlier_choices_to_keep() if self.on_staging() else []

            try:
                self.select_by_text(self.combox_select_element, input_value)
            except:
                self.select_by_value(self.combox_select_element, input_value)
            self.wait_after_interaction(80)
            if self.on_staging():
                self.reselect_if_cleared_on_staging(input_value)
                self.keep_selections_on_staging(already_selected, input_value)
            text = self.get_selected_text(self.combox_select_element)
            print(text)
            if text == input_value:
                print("Selected text: ", input_value)
            else:
                print("reselecting...")
                if "*" in input_value:
                    self.select_by_value(self.combox_select_element, CaseSearchUserInput.ratings[input_value])
                else:
                    self.select_by_text(self.combox_select_element, input_value)
                self.wait_after_interaction(80)
                text = self.get_selected_text(self.combox_select_element)
                print(text)
            time.sleep(2)
        elif property_type == COMBOBOX2:
            self.combox_select_element = self.get_element(self.combox_select2, search_property)
            self.wait_for_element(self.combox_select_element, 50)
            self.select_by_text(self.combox_select_element, input_value)
            self.wait_after_interaction(80)
            print("Selected text: ", input_value)
            time.sleep(2)
        elif property_type == COMBOBOX3:
            self.combox_select_element = self.get_element(self.combox_select, search_property)
            self.wait_for_element(self.combox_select_element, 50)
            self.select_by_partial_text(self.combox_select_element, input_value)
            self.wait_after_interaction(80)
            print("Selected text: ", input_value)
            time.sleep(2)
        if include_blanks == YES:
            self.select_include_blanks(search_property)
        return input_value

    def retype_date_on_staging(self, input_value, attempts=2):
        # Staging: the form can re-render while the date is typed, which leaves the raw text marked invalid
        # instead of a range like "12/30/2022 to 12/30/2022". Retype it once the form is idle again.
        if " to " not in (self.get_attribute(self.search_property, "placeholder") or ""):
            return  # only date range fields convert the typed date into a range
        for attempt in range(1, attempts + 1):
            self.wait_after_interaction(40)
            value = self.get_attribute(self.search_property, "value") or ""
            if " to " in value or value == "":
                return
            print(f"Date field shows '{value}', retyping '{input_value}', attempt {attempt}")
            field = self.driver.find_element(*self.search_property)
            field.send_keys(Keys.CONTROL + "a")
            field.send_keys(Keys.DELETE)
            time.sleep(1)
            self.send_keys(self.search_property, input_value + Keys.TAB)
            time.sleep(2)
            if self.is_present(self.date_picker_close):
                self.click(self.date_picker_close)

    def selected_values(self):
        return self.driver.execute_script(
            "return Array.from(arguments[0].selectedOptions).map(o => o.value).filter(v => v);",
            self.driver.find_element(*self.combox_select_element))

    def earlier_choices_to_keep(self):
        # Only a multi-select keeps its earlier choices. In a single-select the new choice replaces the old one.
        is_multiple = self.driver.execute_script(
            "return arguments[0].multiple;", self.driver.find_element(*self.combox_select_element))
        return self.selected_values() if is_multiple else []

    def keep_selections_on_staging(self, already_selected, input_value, attempts=3):
        # Staging: a slow form refresh can drop dropdown choices a few seconds after they were made (e.g. the
        # first artist of a multi-select), so the search then runs without them. Wait for the form to settle
        # and put back any choice that went missing.
        expected = self.driver.execute_script(
            "const el = arguments[0], text = arguments[1], value = arguments[2];"
            "const o = Array.from(el.options).find(o => o.text.trim() === text || o.value === value);"
            "return o ? o.value : null;",
            self.driver.find_element(*self.combox_select_element), input_value,
            CaseSearchUserInput.ratings.get(input_value, input_value))
        wanted = list(dict.fromkeys(list(already_selected) + ([expected] if expected else [])))
        for attempt in range(1, attempts + 1):
            time.sleep(5)
            self.wait_after_interaction(80)
            missing = [v for v in wanted if v not in self.selected_values()]
            if not missing:
                return
            print(f"Choices {missing} were dropped, selecting them again, attempt {attempt}")
            self.driver.execute_script(
                "const el = arguments[0], values = arguments[1];"
                "Array.from(el.options).forEach(o => { if (values.includes(o.value)) { o.selected = true; } });"
                "if (window.jQuery) { window.jQuery(el).trigger('change'); }"
                "else { el.dispatchEvent(new Event('change', {bubbles: true})); }",
                self.driver.find_element(*self.combox_select_element), missing)

    def reselect_if_cleared_on_staging(self, input_value, attempts=3):
        # Staging: typing in an earlier field triggers a slow form refresh that can drop the dropdown choice.
        for attempt in range(1, attempts + 1):
            selected = self.driver.execute_script(
                "return Array.from(arguments[0].selectedOptions).filter(o => o.value).length;",
                self.driver.find_element(*self.combox_select_element))
            if selected:
                return
            print(f"No option selected for '{input_value}', selecting again, attempt {attempt}")
            time.sleep(5 * attempt)
            self.wait_after_interaction(80)
            if "*" in input_value:
                self.select_by_value(self.combox_select_element, CaseSearchUserInput.ratings[input_value])
            else:
                self.select_by_text(self.combox_select_element, input_value)
            self.wait_after_interaction(80)

    def parse_date_range(self, input_date=None, input_format=None, output_format=None, default=False, no_of_days=0):
        if default:
            today_date = (datetime.today()).date()
            sixty_days_ago = today_date - relativedelta(days=no_of_days)
            # below line works on linux
            if platform.system() == 'Windows':
                print("Current OS is Windows")
                date_ranges = str(sixty_days_ago.strftime("%#m/%#d/%Y")) + " to " + str(today_date.strftime("%#m/%#d/%Y"))
            else:
                print("Current OS is Linux")
                date_ranges = str(sixty_days_ago.strftime("%-m/%-d/%Y")) + " to " + str(today_date.strftime("%-m/%-d/%Y"))
            # the below line works on windows
            # date_ranges = str(sixty_days_ago.strftime("%#m/%#d/%Y")) + " to " + str(today_date.strftime("%#m/%#d/%Y"))
        else:
            date_obj = datetime.strptime(input_date, input_format)
            date_ranges = str(date_obj.strftime(output_format).lstrip('0')) + " to " + str(date_obj.strftime(output_format).lstrip('0'))
        print(date_ranges)
        return str(date_ranges)

    def parse_date(self, input_date=None, input_format=None, output_format=None, ):
        date_obj = datetime.strptime(input_date, input_format)
        parsed_date = str(date_obj.strftime(output_format))
        print(parsed_date)
        return parsed_date

    def check_help_text(self, search_property, help_text_value):
        help_text = (By.XPATH, self.help_text_format.format(search_property, help_text_value, help_text_value))
        self.wait_for_element(help_text)
        assert self.is_present(help_text), "Expected text " + help_text_value + " is not present"
        print("Expected text "+help_text_value+" is present")

    def check_date_range(self, search_property, date_range):
        time.sleep(2)
        date_element = (By.XPATH, self.date_selected.format(date_range, date_range))
        self.search_property = self.get_element(self.search_against_text_property_format, search_property)
        value = self.get_attribute(self.search_property, 'value')
        print('date range: ', date_range)
        print('value: ', value)
        print(date_element)
        assert self.is_present(date_element) or value == date_range, "Date "+date_range+" not present"
        print("Date "+date_range+"  present")

    def add_address(self, address, search_property):
        address_search = self.get_element(self.search_for_address, search_property)
        self.send_keys(address_search, address)
        time.sleep(1)
        self.send_keys(address_search, Keys.TAB)
        time.sleep(2)


    def check_value_on_form(self, city_address, type=HOME):
        if type == HOME:
            city_home = self.get_element(self.city_value_home, city_address)
            assert self.is_present_and_displayed(city_home), "Value "+city_address+" is not present"
            print("Value "+city_address+" is present")
        if type == WORK:
            city_work = self.get_element(self.city_value_work, city_address)
            assert self.is_present_and_displayed(city_work), "Value "+city_address+" is not present"
            print("Value "+city_address+" is present")

    def check_search_screen_title(self, title=None):
        title_on_screen = self.get_element(self.search_screen_title, title)
        if title is not None:
            assert self.is_displayed(title_on_screen), "Value " + title + " is not present"
            print("Value " + title + " is present")
        else:
            assert not self.is_displayed(title_on_screen), "title is present"
            print(" title is not present")

    def check_search_screen_title_sscs(self, title=None):
        title_on_screen_sscs = self.get_element(self.search_screen_title_sscs, title)
        if title is not None:
            assert self.is_displayed(title_on_screen_sscs), "Value " + title + " is not present"
            print("Value " + title + " is present")
        else:
            assert not self.is_displayed(title_on_screen_sscs),  "title is present"
            print(" title is not present")

    def check_search_screen_subtitle(self, subtitle):
        subtitle_on_screen = self.get_element(self.search_screen_subtitle, subtitle)
        assert self.is_displayed(subtitle_on_screen),  "Value " + subtitle + " is not present"
        print("Value " + subtitle + " is present")

    def assert_address_is_hidden(self, hidden_property):
        hidden = self.get_element(self.search_property_name_combobox, hidden_property)
        assert not self.is_displayed(hidden), "Value " + hidden_property + " is present"
        print("Value " + hidden_property + " is not present")

    def select_include_blanks(self, search_property):
        checkbox = self.get_element(self.include_blanks, search_property)
        self.wait_to_click(checkbox)

    def check_validations_on_property(self, search_property, property_type, message=None, required_or_validated=YES):
        validation_message_on_top = self.get_element(self.required_validation_on_top, search_property)
        validation_message_per_prop = None
        validation_message_per_prop2 = None
        if property_type == TEXT_INPUT:
            validation_message_per_prop = (
                By.XPATH, self.required_validation_per_property_text.format(search_property, message))
        elif property_type == COMBOBOX:
            validation_message_per_prop = (
                By.XPATH, self.required_validation_per_property_combox.format(search_property, message))
            validation_message_per_prop2 = (
                By.XPATH, self.required_validation_per_property_combox2.format(search_property, message))
        if required_or_validated == YES:
            # self.wait_after_interaction()
            time.sleep(1)
            assert self.is_displayed(
                validation_message_per_prop) or self.is_displayed(validation_message_per_prop2), f"Required validation missing {validation_message_per_prop2}"
            print(f"Required validation present {validation_message_per_prop}")
            self.scroll_to_top()
            time.sleep(1)
            assert self.is_displayed(
                validation_message_on_top), f"Required validation missing {validation_message_on_top}"
            print(f"Required validation present {validation_message_on_top}")
        elif required_or_validated == NO:
            # self.wait_after_interaction()
            time.sleep(1)
            assert not self.is_displayed(validation_message_per_prop),  f"validation present {validation_message_per_prop}"
            print(f"validation not present {validation_message_per_prop}")
        time.sleep(2)

    def check_dropdown_value(self, search_property, value, present):
        dropdown_values_ = self.get_element(self.dropdown_values, search_property)
        values = self.find_elements_texts(dropdown_values_)
        if present == NO:
            assert value not in values, "Value "+value+" is present"
            print("Value "+value+" is not present")
        if present == YES:
            assert value in values, "Value "+value+" is not present"
            print("Value "+value+" is present")

    def check_eof_navigation(self, eof_nav, menu=None):
        if eof_nav == PREV_MENU or eof_nav == FORM:
            header = self.get_element(self.menu_header, menu)
            assert self.is_displayed(header), f"Navigated to {header}"
            print(f"Not Navigated to {header}")
        elif eof_nav == MENU or FIRST_MENU:
            header = (By.XPATH, self.menu_breadcrumb.format(menu, menu))
            assert self.is_displayed(header), f"Navigated to {header}"
            print(f"Not Navigated to {header}")

        elif eof_nav == HOME_SCREEN:
            assert self.is_displayed(self.webapps_home), f"Navigated to {self.webapps_home}"
            print(f"Not Navigated to {self.webapps_home}")

    def select_case_detail_tab(self, tabname):
        tab = (By.XPATH, self.case_detail_tab.format(tabname))
        self.wait_to_click(tab)

    def check_value_on_case_detail(self, search_property, expected_value, tabname=None):
        if tabname is not None:
            self.select_case_detail_tab(tabname)
        value = (By.XPATH, self.case_detail_value.format(search_property, expected_value))
        self.wait_for_element(value)
        assert self.is_present(value), "Value "+expected_value+" is not present"
        print("Value "+expected_value+" is present")
        self.wait_to_click(self.close_case_detail_tab)

    def check_todays_case_claim_present_on_report(self):
        self.select_by_text(self.case_type_select, "commcare-case-claim")
        self.wait_to_click(self.report_apply_filters)
        date_on_report =  str(datetime.now(timezone.utc).strftime("%b %d, %Y"))
        # date_on_report = str((datetime.today()).date().strftime("%b %d, %Y"))
        recent_claim_case = (By.XPATH, self.commcare_case_claim_case.format(date_on_report))
        print(date_on_report, recent_claim_case)
        try:
            self.wait_for_element(self.result_table, 300)
            self.wait_for_element(self.report_content_id, 120)
            print("Report loaded successfully!")
            if self.is_present(recent_claim_case):
                print("Value " + date_on_report + " is present")
            else:
                print("Value "+date_on_report+" is not present")
        except AssertionError:
            logging.basicConfig(filename='logs.log', encoding='utf-8', level=logging.DEBUG)
            logging.warning("Elastic search is taking too long to update the case")

    def select_all_cases_and_check_selected_cases_present_on_form(self):
        self.wait_to_click(self.select_all_checkbox)
        time.sleep(3)
        song_names = self.find_elements_texts(self.case_names)
        song_names_on_case_list = list(filter(None, song_names))
        print("Selected cases: ", song_names_on_case_list)
        self.wait_to_click(self.multi_select_continue)
        print("Waiting for the form to load")
        self.wait_after_interaction(50)
        self.wait_for_disappear(self.multi_select_continue, 100)
        self.wait_for_element(self.webform_section, 100)
        self.wait_for_element((By.XPATH, self.song_label.format(song_names_on_case_list[0])))
        for item in song_names_on_case_list:
            self.scroll_to_element((By.XPATH, self.song_label.format(item)))
            assert self.is_present_and_displayed((By.XPATH, self.song_label.format(item))), "Song "+item+" is not present in the form"
            print("Song "+item+" is present in the form")
        # song_names_on_form = self.find_elements_texts(self.selected_case_names_on_forms)
        # stripped = list(filter(None, [s.replace("song: by", "") for s in song_names_on_form]))
        # stripped_final = list([s.lstrip() for s in stripped])
        # print("Present cases: ", stripped_final)
        # assert stripped_final == song_names_on_case_list, \
        #     f"No, form songs {stripped_final} doesn't match case list songs{song_names_on_case_list}"

    def check_label_in_form(self, expected_value):
        rating_on_form = self.find_elements_texts(self.selected_case_names_on_forms)
        for rating_value in rating_on_form:
            if rating_value is not None or rating_value != '':
                print(rating_value, expected_value)
                assert expected_value in rating_value, "Value "+expected_value+" is not present"
                print("Value "+expected_value+" is present")
            else:
                print("No value present")

    def check_if_checkbox_selected(self, search_property, values):
        for value in values:
            search_property_checked_xpath = (By.XPATH, self.search_property_checked.format(search_property, value - 1))
            self.is_present(search_property_checked_xpath)
        list_string = map(str, values)
        return list(list_string)

    def select_checkbox(self, search_property, values, select_by_value):
        if select_by_value == text:
            checkbox_xpath = (By.XPATH, self.checkbox_xpath.format(search_property, values))
            self.wait_for_element(checkbox_xpath)
            # self.scroll_to_element(checkbox_xpath)
            time.sleep(3)
            self.wait_to_click(checkbox_xpath)
            time.sleep(3)
        elif select_by_value == index:
            for value in values:
                checkbox_xpath = (By.XPATH, self.checkbox_xpath.format(search_property, value - 1))
                self.wait_to_click(checkbox_xpath)
                time.sleep(3)
            list_string = map(str, values)
            return list(list_string)

    def check_clear_button_in_singleselect_combobox(self, expected, search_property):
        remove_selection = self.get_element(self.remove_combobox_selection, search_property)
        if expected == YES:
            assert self.is_present(remove_selection), "Property "+search_property+" is not present"
            print("Property "+search_property+" is present")
        if expected == NO:
            assert not self.is_present(remove_selection),  "Property "+search_property+" is present"
            print("Property "+search_property+" is not present")

    def select_rating_answer_(self, rating_input):
        rating_selection = self.get_element(self.rating_answer, rating_input)
        self.wait_to_click(rating_selection)

    def check_values_selected(self, search_property, value_list, rating=None):
        bool_value = None
        if rating == YES:
            for item in value_list:
                selected_value = (By.XPATH,self.selected_dropdown_item.format(search_property, item, CaseSearchUserInput.ratings[item]))
                if self.is_present(selected_value):
                    assert True, f"Expected item {selected_value} not present"
                    print(f"Expected item {selected_value} present")
                    bool_value=True
                else:
                    print(f"Expected item {selected_value} not present")
                    bool_value = False
        return bool_value

    def check_search_bar(self):
        self.is_present_and_displayed(self.search_bar)
        print("we are able to see the search bar present where case search settings off ")

    def search_song_in_search_form(self, webapps, song):
        """Split screen has no omni search box and the default list may not include the song,
        so search for it by name in the search form."""
        webapps.clear_selections_on_case_search_page()
        self.search_against_property(search_property=CaseSearchUserInput.song_name,
                                     input_value=song,
                                     property_type=TEXT_INPUT)
        webapps.search_button_on_case_search_page()
