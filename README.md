# Web-based Real Estate Search and Sales Management System with AI Property Price Estimation

Final project: Mohamed Osman Ahmed Osman Mohamed (PI23E), Vilniaus kolegija.

Flask + SQLite web application for searching Munich property listings, managing
listings and client enquiries, and estimating property prices with a
scikit-learn Random Forest model.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

python ml/generate_dataset.py   # creates ml/data/properties.csv (500 synthetic Munich rows)
python ml/train_model.py        # trains the model -> ml/models/model.pkl + metrics.json
python scripts/init_db.py       # creates instance/real_estate.db with demo data + AI estimates
python run.py                   # open http://127.0.0.1:5000  (Mac: PORT=5001 python run.py)
```

On a Mac you can also double-click `start_demo.command`. It does all of the
above and opens the browser at http://127.0.0.1:5001.

Run the tests:

```bash
python -m unittest -v
```

Demo agent accounts (development only) are defined in `scripts/init_db.py` → `DEMO_USERS`.

## Project structure

```
run.py                    starts the development server
config.py                 settings: secret key, database, dataset and model paths
requirements.txt          pinned library versions
app/
  __init__.py             application factory (create_app), blueprints, error pages
  db.py                   data-access layer: all SQL queries
  schema.sql              tables (users, properties, enquiries), constraints, indexes
  constants.py            districts, property types, statuses
  validation.py           server-side validation of all forms
  price_model.py          PriceModel class: predict(), likely range, explain()
                          ("why this price?" from the trees' decision paths)
  market_stats.py         numbers for the market statistics page and the 3D map
  comparables.py          the most similar properties of the dataset
  routes/                 main, auth, properties, enquiries, estimate, statistics
  templates/              HTML pages (Jinja2)
  static/css/style.css    stylesheet
  static/js/live_estimate.js   live AI estimate on the add/edit form
  static/js/what_if.js    what-if sliders and live chart on the estimate page
  static/js/map.js        listings map with price tags
  static/js/price_map.js  3D price map of the districts
  static/data/munich_districts.geojson   district shapes (OpenStreetMap, ODbL)
ml/
  generate_dataset.py     generates the synthetic Munich dataset
  train_model.py          trains + evaluates the models, saves the best one
  evaluate_real_data.py   tests the same method on 2,930 real house sales (Ames, USA)
  data/AmesHousing.txt    the Ames Housing dataset (De Cock, 2011)
  data/properties.csv     the dataset
  models/model.pkl        the trained model
  models/metrics.json     scores of the last training run
scripts/init_db.py        creates the database with demo data
scripts/build_district_shapes.py   builds the district shapes from OpenStreetMap data
tests/test_app.py         automated tests, named after the requirements (FR/NFR)
docs/DATA_SOURCES.md      where the dataset's numbers come from
start_demo.command        double-click on a Mac to reset the demo data and start the app
```

## The price model

* **Dataset:** 500 synthetic Munich properties. District price levels and the
  house discount come from published market data (Sprengnetter data via
  David & Jacques Immobilien, December 2026); building age, rooms and ±8% noise
  are documented assumptions. See `ml/generate_dataset.py`.
* **Features:** district, area_sqm, rooms, property_type, year_built.
* **Target:** price per m² (final price = predicted price per m² × area).
* **Models compared:** Linear Regression (baseline) and Random Forest;
  the one with the lowest mean percentage error is saved.
* **Result on the 20% test set:** Random Forest: R² 0.93, mean absolute
  error ≈ €102,000, mean error 8.8%.
* **Check on real sales:** `python ml/evaluate_real_data.py` runs the same
  pipeline on the Ames Housing dataset (real sales, USA, 2006 to 2010).
  Random Forest: 11.3% mean error, against 16.5% for a simple district
  average without machine learning.

## Requirements covered

FR-1 browse · FR-2 search/filter (city, district, type, rooms, price) · FR-3 details ·
FR-4 price estimate · FR-5 send enquiry · FR-6 login · FR-7/8/9 add/edit/delete ·
FR-10 view enquiries · FR-11 estimate next to asking price · FR-12 train model

Extras:
* **Market statistics** (`/statistics/`): average price per m² per district and type,
  the model's feature importance and the model comparison.
* **Training dataset** (`/statistics/dataset`): all 500 training rows with filters,
  sorting and a CSV download.
* **Train the model** (`/statistics/train`, admin only): runs the same training as
  `python ml/train_model.py` from the website and shows its output.
* **Enquiry status**: enquiries are new or answered; the menu shows how many are new.
* **Map** (`/properties/map`): the search results on a map of Munich (Leaflet and
  OpenStreetMap, needs internet), as price tags coloured by the AI price check.
* **Why this price?**: every estimate is split into a starting value and what
  each input added or took away, shown as a chart. It follows each of the 300
  trees from its root to the leaf the property ends in and credits every step
  to the input that the split used, so the parts add up exactly to the estimate.
* **What if?** (`/estimate/`): sliders for area, rooms and year; the price, the
  range and the chart update live while you move them.
* **3D price map** (`/statistics/price-map`): each district raised in its real
  shape, the height and colour from the average price per m², on an
  OpenStreetMap vector map with 3D buildings close up (MapLibre GL and
  OpenFreeMap, needs internet).
* **Similar properties**: on every listing and estimate, the five most similar
  properties of the dataset and the price they suggest, next to the AI estimate.
