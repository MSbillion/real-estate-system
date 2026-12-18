"""
Automated tests for the whole system.

Run from the project root:
    python -m unittest -v

Each test gets a FRESH temporary copy of the demo database, so tests never
change the real data and do not depend on each other. Tests that need the
AI model are skipped if ml/models/model.pkl has not been trained yet.

The test names refer to the requirements in the report (FR-x, NFR-x).
"""
import os
import re
import tempfile
import unittest

from config import Config
from app import create_app
from app.price_model import PriceModel
from scripts.init_db import DEMO_PROPERTIES, create_demo_database

MODEL_READY = os.path.exists(Config.MODEL_PATH)
LISTINGS = len(DEMO_PROPERTIES)       # 60 demo listings
NEW_ID = LISTINGS + 1                 # id of the first listing a test adds


class TestConfig(Config):
    TESTING = True
    DATABASE = os.path.join(tempfile.mkdtemp(), "test.db")


class SystemTests(unittest.TestCase):

    def setUp(self):
        create_demo_database(TestConfig.DATABASE, Config.MODEL_PATH)
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

    # ---------- helpers ----------
    def login(self, username="admin", password="admin123"):
        return self.client.post("/auth/login",
                                data={"username": username, "password": password})

    def result_count(self, url):
        html = self.client.get(url).get_data(as_text=True)
        return int(re.search(r"(\d+) results?", html).group(1))

    def valid_property(self, **changes):
        data = dict(title="Test flat", description="", city="munich", district="Schwabing",
                    address="Teststraße 1", property_type="apartment", area_sqm="70",
                    rooms="3", year_built="2000", price="650000", status="for_sale")
        data.update(changes)
        return data

    # ---------- FR-1 / FR-2: browse, search and filter ----------
    def test_fr1_browse_all_listings(self):
        self.assertEqual(self.result_count("/properties/"), LISTINGS)

    def test_fr2_filters(self):
        self.assertEqual(self.result_count("/properties/?district=Schwabing"), 6)
        self.assertEqual(self.result_count("/properties/?type=house"), 11)
        self.assertEqual(self.result_count("/properties/?min_rooms=5"), 13)
        self.assertEqual(self.result_count("/properties/?min_price=500000&max_price=800000"), 15)
        self.assertEqual(self.result_count("/properties/?city=munich"), LISTINGS)  # case-insensitive
        self.assertEqual(self.result_count("/properties/?district=Giesing&type=apartment"), 3)

    def card_prices(self, url):
        html = self.client.get(url).get_data(as_text=True)
        return [int(x.replace(",", "")) for x in re.findall(r'class="card-price">€ ([\d,]+)', html)]

    def test_fr2_sorting(self):
        prices = self.card_prices("/properties/?sort=price_desc")
        self.assertEqual(prices, sorted(prices, reverse=True))
        self.assertEqual(prices[0], max(p[8] for p in DEMO_PROPERTIES))
        prices = self.card_prices("/properties/?sort=price_asc&page=2")
        self.assertEqual(prices, sorted(prices))

    def test_keyword_search(self):
        self.assertEqual(self.result_count("/properties/?q=garden"), 13)
        self.assertEqual(self.result_count("/properties/?q=garden&type=house"), 9)
        self.assertEqual(self.result_count("/properties/?q=Amalienstraße"), 1)    # address
        self.assertEqual(self.result_count("/properties/?q=GARDEN+garage"), 2)    # every word must match
        self.assertEqual(self.result_count("/properties/?q=%25"), 0)              # "%" is text, not a wildcard
        self.assertEqual(self.result_count("/properties/?q=_"), 0)
        self.assertEqual(self.result_count("/properties/?q=x'+OR+'1'='1"), 0)

    def test_filter_chips_remove_one_filter(self):
        html = self.client.get("/properties/?q=garden&type=house&page=2").get_data(as_text=True)
        self.assertIn("“garden”", html)
        self.assertIn('href="/properties/?type=house"', html)     # remove the words, keep the type
        self.assertIn('href="/properties/?q=garden"', html)       # remove the type, keep the words

    def test_results_are_split_into_pages(self):
        html = self.client.get("/properties/").get_data(as_text=True)
        self.assertEqual(html.count('class="card"'), 12)
        self.assertIn("showing 1 to 12", html)
        self.assertIn('href="/properties/?page=5"', html)
        html = self.client.get("/properties/?page=5").get_data(as_text=True)
        self.assertIn(f"showing 49 to {LISTINGS}", html)
        seen = set()
        for page in range(1, 6):
            html = self.client.get(f"/properties/?page={page}").get_data(as_text=True)
            seen.update(re.findall(r'class="card" href="/properties/(\d+)"', html))
        self.assertEqual(len(seen), LISTINGS)                   # every listing on exactly one page
        self.assertEqual(self.client.get("/properties/?page=99").status_code, 200)
        self.assertEqual(self.client.get("/properties/?page=abc").status_code, 200)

    def test_save_listings(self):
        self.assertIn("You have not saved any listings yet",
                      self.client.get("/properties/saved").get_data(as_text=True))
        result = self.client.post("/properties/4/save", headers={"X-Requested-With": "fetch"}).get_json()
        self.assertEqual(result, {"saved": True, "count": 1})
        self.client.post("/properties/9/save", data={"next": "/properties/?type=house"})
        html = self.client.get("/properties/saved").get_data(as_text=True)
        self.assertIn("Penthouse with Alps view", html)
        self.assertLess(html.index("Townhouse close to the park"), html.index("Penthouse with Alps view"))
        result = self.client.post("/properties/4/save", headers={"X-Requested-With": "fetch"}).get_json()
        self.assertEqual(result, {"saved": False, "count": 1})    # a second click removes it
        self.assertEqual(self.client.post("/properties/999/save").status_code, 404)

    def test_save_only_redirects_to_this_site(self):
        response = self.client.post("/properties/4/save", data={"next": "/properties/?type=house"})
        self.assertTrue(response.headers["Location"].endswith("/properties/?type=house"))
        for bad in ["https://evil.example", "//evil.example", ""]:
            response = self.client.post("/properties/4/save", data={"next": bad})
            self.assertTrue(response.headers["Location"].endswith("/properties/4"))

    def test_monthly_payment(self):
        from app.finance import monthly_payment, payment_plan
        self.assertAlmostEqual(monthly_payment(973000, 3.8, 20), 5794, delta=1)
        self.assertAlmostEqual(monthly_payment(120000, 0, 10), 1000)
        self.assertEqual(monthly_payment(0, 3.8, 25), 0)
        plan = payment_plan(1000000, deposit=20)
        self.assertEqual(plan["loan"], 800000)
        self.assertAlmostEqual(plan["cash_needed"], 200000 + 90700)   # deposit + 9.07% costs

    def test_payment_calculator_is_shown(self):
        html = self.client.get("/properties/2").get_data(as_text=True)
        self.assertIn('id="payment" data-price="1390000"', html)
        self.assertIn("per month", html)
        self.assertIn("Property transfer tax", html)

    def test_fr2_invalid_input_is_ignored(self):
        response = self.client.get("/properties/?min_price=abc&type=castle&sort=DROP+TABLE")
        self.assertEqual(response.status_code, 200)

    def test_nfr3_sql_injection_has_no_effect(self):
        self.assertEqual(self.result_count("/properties/?city=x'+OR+'1'='1"), 0)
        self.assertEqual(self.result_count("/properties/"), LISTINGS)

    # ---------- FR-3 / NFR-7: details and missing records ----------
    def test_fr3_details_page(self):
        html = self.client.get("/properties/1").get_data(as_text=True)
        self.assertIn("Amalienstraße 40", html)
        self.assertIn("AI estimate", html)
        self.assertIn("Send enquiry", html)

    def test_nfr7_missing_listing_shows_clear_message(self):
        response = self.client.get("/properties/999")
        self.assertEqual(response.status_code, 404)
        self.assertIn("does not exist", response.get_data(as_text=True))

    # ---------- FR-4 / FR-11 / FR-12: AI price estimation ----------
    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_fr4_estimate_page(self):
        response = self.client.post("/estimate/", data=dict(
            district="Schwabing", property_type="apartment",
            area_sqm="80", rooms="3", year_built="2000"))
        self.assertIn("Estimated market price", response.get_data(as_text=True))
        self.assertRegex(response.get_data(as_text=True), r"€ \d{3},\d{3}")

    def test_fr4_estimate_page_validation(self):
        response = self.client.post("/estimate/", data=dict(
            district="Nowhere", property_type="castle", area_sqm="-5", rooms="x", year_built="3000"))
        html = response.get_data(as_text=True)
        for message in ["Choose a district", "Choose a property type",
                        "Area must be", "Rooms must be", "Year must be"]:
            self.assertIn(message, html)

    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_fr4_estimate_api(self):
        response = self.client.get("/estimate/api?district=Pasing&area_sqm=70&rooms=3"
                                   "&property_type=apartment&year_built=1995")
        self.assertEqual(response.status_code, 200)
        self.assertGreater(response.get_json()["estimated_price"], 100000)
        self.assertEqual(self.client.get("/estimate/api?district=Pasing").status_code, 400)

    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_price_range_contains_estimate(self):
        model = PriceModel(Config.MODEL_PATH)
        estimate = model.predict("Schwabing", 80, 3, "apartment", 2005)
        low, high = model.predict_range("Schwabing", 80, 3, "apartment", 2005)
        self.assertLess(low, estimate)
        self.assertGreater(high, estimate)
        html = self.client.post("/estimate/", data=dict(
            district="Schwabing", property_type="apartment",
            area_sqm="80", rooms="3", year_built="2005")).get_data(as_text=True)
        self.assertIn("Likely between", html)
        self.assertIn("likely", self.client.get("/properties/1").get_data(as_text=True))

    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_explanation_adds_up_to_the_estimate(self):
        """Starting value + every input's part = the model's own estimate."""
        model = PriceModel(Config.MODEL_PATH)
        for case in [("Schwabing", 80, 3, "apartment", 2005),
                     ("Perlach", 45, 2, "studio", 1972),
                     ("Altstadt", 160, 5, "penthouse", 1912)]:
            explanation = model.explain(*case)
            total = explanation["start"] + sum(s["amount"] for s in explanation["steps"])
            self.assertAlmostEqual(total, model.predict(*case), delta=1500)
            self.assertEqual({s["feature"] for s in explanation["steps"]},
                             {"district", "area_sqm", "rooms", "property_type", "year_built"})

    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_explanation_follows_the_data(self):
        """A central district adds to the price, an outer one takes away."""
        model = PriceModel(Config.MODEL_PATH)
        def district_part(district):
            steps = model.explain(district, 80, 3, "apartment", 2000)["steps"]
            return next(s["amount"] for s in steps if s["feature"] == "district")
        self.assertGreater(district_part("Altstadt"), 0)
        self.assertLess(district_part("Trudering"), 0)

    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_why_this_price_is_shown(self):
        html = self.client.post("/estimate/", data=dict(
            district="Schwabing", property_type="apartment",
            area_sqm="80", rooms="3", year_built="2005")).get_data(as_text=True)
        self.assertIn("Why this price?", html)
        self.assertIn("Starting point", html)
        self.assertIn("Why does the AI estimate", self.client.get("/properties/1").get_data(as_text=True))

    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_api_returns_range_and_explanation(self):
        data = self.client.get("/estimate/api?district=Schwabing&area_sqm=80&rooms=3"
                               "&property_type=apartment&year_built=2005").get_json()
        low, high = data["range"]
        self.assertLess(low, data["estimated_price"])
        self.assertGreater(high, data["estimated_price"])
        self.assertEqual(len(data["explanation"]["steps"]), 5)
        self.assertEqual(data["per_sqm"], round(data["estimated_price"] / 80))

    def test_estimate_page_has_sliders(self):
        html = self.client.get("/estimate/").get_data(as_text=True)
        self.assertEqual(html.count('class="slider"'), 3)
        self.assertIn("what_if.js", html)

    def test_3d_price_map(self):
        response = self.client.get("/statistics/price-map")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Munich property prices in 3D", html)
        for district in ["Altstadt", "Pasing", "Trudering"]:
            self.assertIn(district, html)
        self.assertIn("integrity=", html)       # map library checked by the browser

    def test_price_map_data(self):
        from app.constants import DISTRICT_COORDINATES
        from app.market_stats import district_map_data
        districts = district_map_data(Config.DATASET_PATH, DISTRICT_COORDINATES)
        self.assertEqual(len(districts), 12)
        prices = [d["price_sqm"] for d in districts]
        self.assertEqual(prices, sorted(prices, reverse=True))   # rank 1 is the dearest
        self.assertEqual(sum(d["count"] for d in districts), 500)
        self.assertEqual(district_map_data("missing.csv", DISTRICT_COORDINATES), [])

    def test_district_shapes_file(self):
        import json
        from app.constants import DISTRICTS
        path = os.path.join(os.path.dirname(__file__), "..", "app", "static", "data",
                            "munich_districts.geojson")
        with open(path, encoding="utf-8") as file:
            shapes = json.load(file)["features"]
        self.assertEqual(len(shapes), 25)                       # Munich's city districts
        linked = {f["properties"]["district"] for f in shapes} - {None}
        self.assertEqual(linked, set(DISTRICTS))                # every dataset district has a shape

    def test_district_shape_helpers(self):
        from scripts.build_district_shapes import join_ways, simplify
        # Two halves of a square, one of them in the wrong direction, become one closed ring
        rings = join_ways([[(0, 0), (1, 0), (1, 1)], [(0, 0), (0, 1), (1, 1)]])
        self.assertEqual(len(rings), 1)
        self.assertEqual(rings[0][0], rings[0][-1])
        self.assertEqual(len(rings[0]), 5)
        # A point that hardly leaves the straight line is dropped, a corner is kept
        self.assertEqual(simplify([(0, 0), (1, 0.00001), (2, 0)], 0.001), [(0, 0), (2, 0)])
        self.assertEqual(len(simplify([(0, 0), (1, 1), (2, 0)], 0.001)), 3)

    def test_similar_properties(self):
        from app.comparables import find_comparables
        result = find_comparables(Config.DATASET_PATH, "Schwabing", 80, 3, "apartment", 2005)
        rows = result["rows"]
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r["district"] == "Schwabing" for r in rows))
        similarities = [r["similarity"] for r in rows]
        self.assertEqual(similarities, sorted(similarities, reverse=True))   # closest first
        average = sum(r["price_sqm"] for r in rows) / 5
        self.assertAlmostEqual(result["suggested_price"], average * 80, delta=1000)
        self.assertIsNone(find_comparables("missing.csv", "Schwabing", 80, 3, "apartment", 2005))

    def test_identical_property_is_a_perfect_match(self):
        from app.comparables import find_comparables
        first = __import__("pandas").read_csv(Config.DATASET_PATH).iloc[0]
        result = find_comparables(Config.DATASET_PATH, first["district"], first["area_sqm"],
                                  first["rooms"], first["property_type"], first["year_built"])
        self.assertEqual(result["rows"][0]["similarity"], 100)

    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_similar_properties_are_shown(self):
        self.assertIn("Similar properties", self.client.get("/properties/1").get_data(as_text=True))
        data = self.client.get("/estimate/api?district=Pasing&area_sqm=70&rooms=3"
                               "&property_type=apartment&year_built=1995").get_json()
        self.assertEqual(len(data["comparables"]["rows"]), 5)

    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_fr12_model_is_sensible(self):
        """Basic sanity checks on the trained model's behaviour."""
        model = PriceModel(Config.MODEL_PATH)
        small = model.predict("Schwabing", 50, 2, "apartment", 2000)
        large = model.predict("Schwabing", 120, 4, "apartment", 2000)
        central = model.predict("Altstadt", 80, 3, "apartment", 2000)
        outer = model.predict("Perlach", 80, 3, "apartment", 2000)
        self.assertGreater(large, small)        # bigger flat costs more
        self.assertGreater(central, outer)      # central district costs more

    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_fr11_estimate_saved_with_new_listing(self):
        self.login()
        self.client.post("/properties/new", data=self.valid_property())
        html = self.client.get(f"/properties/{NEW_ID}").get_data(as_text=True)
        self.assertRegex(html, r'class="price estimate">€ \d{3},\d{3}')

    # ---------- FR-5 / FR-10: enquiries ----------
    def test_fr5_send_enquiry(self):
        response = self.client.post("/enquiries/property/1", data=dict(
            name="Max Muster", email="max@example.com", phone="+49 89 123456",
            message="Viewing on Friday?"), follow_redirects=True)
        self.assertIn("Your enquiry was sent", response.get_data(as_text=True))

    def test_fr5_enquiry_validation(self):
        response = self.client.post("/enquiries/property/1", data=dict(
            name="", email="not-an-email", phone="abc", message=""))
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 400)
        for message in ["enter your name", "valid e-mail", "Phone may contain", "write a message"]:
            self.assertIn(message, html)
        self.assertIn('value="not-an-email"', html)          # typed value is kept

    def test_fr10_admin_sees_all_enquiries(self):
        self.login()
        html = self.client.get("/enquiries/").get_data(as_text=True)
        self.assertIn("3 in total", html)

    def test_fr10_agent_sees_only_own_enquiries(self):
        self.login("agent", "agent123")
        html = self.client.get("/enquiries/").get_data(as_text=True)
        self.assertIn("1 in total", html)                     # only the studio enquiry
        self.assertIn("Lukas Schmidt", html)
        self.assertNotIn("Anna Weber", html)

    def test_fr10_enquiries_need_login(self):
        response = self.client.get("/enquiries/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/auth/login", response.headers["Location"])

    # ---------- FR-6 / NFR-3: authentication ----------
    def test_fr6_login_and_logout(self):
        response = self.login()
        self.assertEqual(response.status_code, 302)
        self.assertIn("/properties/manage", response.headers["Location"])
        self.client.get("/auth/logout")
        self.assertEqual(self.client.get("/properties/manage").status_code, 302)

    def test_fr6_wrong_password_rejected(self):
        response = self.login("admin", "wrong")
        self.assertIn("Invalid username or password", response.get_data(as_text=True))

    def test_nfr3_open_redirect_blocked(self):
        response = self.client.post("/auth/login?next=//evil.com",
                                    data={"username": "admin", "password": "admin123"})
        self.assertNotIn("evil.com", response.headers["Location"])

    def test_nfr3_passwords_are_hashed(self):
        from app.db import get_connection
        conn = get_connection(TestConfig.DATABASE)
        stored = conn.execute("SELECT password_hash FROM users WHERE username='admin'").fetchone()[0]
        conn.close()
        self.assertNotEqual(stored, "admin123")
        self.assertTrue(stored.startswith("pbkdf2:sha256"))

    # ---------- FR-7 / FR-8 / FR-9: manage listings ----------
    def test_fr7_add_listing(self):
        self.login("agent", "agent123")
        response = self.client.post("/properties/new", data=self.valid_property())
        self.assertIn(f"/properties/{NEW_ID}", response.headers["Location"])
        html = self.client.get(f"/properties/{NEW_ID}").get_data(as_text=True)
        self.assertIn("Munich", html)                         # "munich" -> "Munich"
        self.assertIn("agent", html)

    def test_nfr6_invalid_listing_not_saved(self):
        self.login()
        response = self.client.post("/properties/new", data=self.valid_property(
            title="", price="-5", rooms="abc", district="Nowhere", year_built="3000"))
        html = response.get_data(as_text=True)
        for message in ["Title is required", "Price must be", "Rooms must be",
                        "Choose a district", "Year must be"]:
            self.assertIn(message, html)
        self.assertEqual(self.result_count("/properties/"), LISTINGS)

    def test_fr8_edit_own_listing(self):
        self.login("agent", "agent123")
        response = self.client.post("/properties/3/edit",
                                    data=self.valid_property(price="410000", status="sold"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("€ 410,000", self.client.get("/properties/3").get_data(as_text=True))

    def test_fr8_agent_cannot_edit_others_listing(self):
        self.login("agent", "agent123")
        self.assertEqual(self.client.get("/properties/1/edit").status_code, 403)
        self.assertEqual(self.client.post("/properties/1/delete").status_code, 403)

    def test_fr9_delete_listing_and_its_enquiries(self):
        self.login()
        self.client.post("/properties/1/delete")
        self.assertEqual(self.client.get("/properties/1").status_code, 404)
        self.assertIn("2 in total", self.client.get("/enquiries/").get_data(as_text=True))

    def test_fr9_delete_requires_post(self):
        self.login()
        self.assertEqual(self.client.get("/properties/1/delete").status_code, 405)

    def test_management_page_shows_only_own_listings(self):
        self.login("agent", "agent123")
        html = self.client.get("/properties/manage").get_data(as_text=True)
        self.assertIn("My listings", html)
        self.assertIn("Compact studio", html)
        self.assertNotIn("Penthouse with Alps view", html)

    # ---------- Market statistics page ----------
    def test_statistics_page_shows_market_and_model(self):
        html = self.client.get("/statistics/").get_data(as_text=True)
        self.assertIn("Average price per m² by district", html)
        self.assertIn("Altstadt", html)
        if os.path.exists(Config.METRICS_PATH):
            self.assertIn("Model comparison", html)
            self.assertIn("Random Forest", html)

    def test_statistics_most_expensive_district_first(self):
        from app.market_stats import price_levels
        levels = price_levels(Config.DATASET_PATH, "district")
        self.assertEqual(len(levels), 12)
        self.assertEqual(sum(d["count"] for d in levels), 500)
        prices = [d["price_sqm"] for d in levels]
        self.assertEqual(prices, sorted(prices, reverse=True))

    def test_statistics_page_works_without_trained_model(self):
        class NoModelConfig(TestConfig):
            METRICS_PATH = os.path.join(tempfile.mkdtemp(), "missing.json")
        client = create_app(NoModelConfig).test_client()
        response = client.get("/statistics/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("has not been trained yet", response.get_data(as_text=True))

    # ---------- Training dataset browser ----------
    def test_dataset_page_filters_and_pages(self):
        html = self.client.get("/statistics/dataset").get_data(as_text=True)
        self.assertIn("Rows 1 to 50 of 500", html)
        html = self.client.get("/statistics/dataset?district=Perlach").get_data(as_text=True)
        self.assertRegex(html, r"Rows 1 to \d+ of \d+")
        self.assertNotIn("<td>Schwabing</td>", html)
        # strange values are ignored instead of causing an error
        response = self.client.get("/statistics/dataset?page=abc&type=castle&sort=x")
        self.assertEqual(response.status_code, 200)

    def test_dataset_csv_download(self):
        response = self.client.get("/statistics/dataset.csv")
        self.assertEqual(response.status_code, 200)
        first_line = response.get_data(as_text=True).splitlines()[0]
        self.assertEqual(first_line, "district,area_sqm,rooms,property_type,year_built,price")
        response.close()

    # ---------- Train the model from the website (admin only) ----------
    def test_train_page_admin_only(self):
        self.assertEqual(self.client.get("/statistics/train").status_code, 302)   # not logged in
        self.login("agent", "agent123")
        self.assertEqual(self.client.get("/statistics/train").status_code, 403)

    def test_admin_can_train_model(self):
        folder = tempfile.mkdtemp()      # never overwrite the real model in a test

        class TrainConfig(TestConfig):
            MODEL_PATH = os.path.join(folder, "model.pkl")
            METRICS_PATH = os.path.join(folder, "metrics.json")
        self.client = create_app(TrainConfig).test_client()
        self.login()
        html = self.client.post("/statistics/train").get_data(as_text=True)
        self.assertIn("Training finished", html)
        self.assertIn("Best model (lowest mean % error)", html)
        self.assertTrue(os.path.exists(TrainConfig.MODEL_PATH))
        self.assertTrue(os.path.exists(TrainConfig.METRICS_PATH))

    # ---------- Enquiry status ----------
    def test_enquiry_status_and_menu_counter(self):
        self.login()
        html = self.client.get("/enquiries/").get_data(as_text=True)
        self.assertIn("3 in total, 2 new", html)
        self.assertIn('class="count">2<', html)
        self.client.post("/enquiries/2/status", data={"status": "answered"})
        html = self.client.get("/enquiries/").get_data(as_text=True)
        self.assertIn("3 in total, 1 new", html)

    def test_agent_cannot_change_other_agents_enquiry(self):
        self.login("agent", "agent123")
        response = self.client.post("/enquiries/1/status", data={"status": "new"})
        self.assertEqual(response.status_code, 403)
        response = self.client.post("/enquiries/2/status", data={"status": "deleted"})
        self.assertEqual(response.status_code, 400)

    # ---------- Map ----------
    def test_home_page(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('action="/properties/"', html)             # search form
        self.assertIn("Newest listings", html)
        self.assertIn("/properties/?district=Altstadt", html)   # district tiles
        self.assertIn("Average AI error", html)
        self.assertEqual(html.count('class="property-art"'), len(re.findall(r'class="card"', html)))

    @unittest.skipUnless(MODEL_READY, "model not trained")
    def test_home_page_deals_are_below_the_estimate(self):
        with self.app.app_context():
            from app import db
            deals = db.best_deals()
            latest = db.latest_listings()
        self.assertTrue(deals)
        for p in deals:
            self.assertEqual(p["status"], "for_sale")
            self.assertLess(p["price"], p["estimated_price"])
        self.assertEqual([p["diff"] for p in deals], sorted(p["diff"] for p in deals))
        self.assertEqual(len(latest), 6)
        self.assertTrue(all(p["status"] == "for_sale" for p in latest))

    def test_menu_marks_the_current_page(self):
        html = self.client.get("/estimate/").get_data(as_text=True)
        self.assertRegex(html, r'href="/estimate/"\s*class="active"')

    def test_map_uses_search_filters(self):
        html = self.client.get("/properties/map").get_data(as_text=True)
        self.assertIn(f"{LISTINGS} listings in Munich", html)
        html = self.client.get("/properties/map?type=house").get_data(as_text=True)
        self.assertIn("11 listings in Munich", html)

    def test_method_beats_baseline_on_real_sales(self):
        from ml.evaluate_real_data import load_ames, run
        sales = load_ames()
        self.assertEqual(list(sales.columns),
                         ["district", "area_sqm", "rooms", "property_type", "year_built", "price"])
        self.assertFalse(sales.isna().any().any())
        results = run(log=lambda line: None)["results"]
        self.assertLess(results["Random Forest"]["MAPE"],
                        results["District average (no ML)"]["MAPE"])

    def test_price_comparison_rule(self):
        from app.price_model import compare_price
        self.assertEqual(compare_price(100, None), None)
        self.assertEqual(compare_price(104, 100)[0], "fair")
        self.assertEqual(compare_price(110, 100)[0], "high")
        self.assertEqual(compare_price(90, 100)[0], "low")


if __name__ == "__main__":
    unittest.main()
