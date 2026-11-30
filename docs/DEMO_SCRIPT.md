# Demo script: committee presentation

About 8 to 10 minutes. The demo follows the use cases in Table 4 of the report,
and each step shows one or more functional requirements (FR).

## Before the presentation (5 minutes)

1. Double-click **`start_demo.command`** in the project folder
   (or in Terminal: `./start_demo.command`).
   It resets the demo data, starts the server and opens the browser.
2. Check that the home page opens at http://127.0.0.1:5001
3. In a second browser tab, open the **Agent login** page but do not log in yet.
4. Turn off notifications, close other apps, zoom the browser to 125% so the
   committee can read it.

The demo works **without internet**: everything runs on the laptop.

Demo accounts (development only):

| Role  | Username | Password |
|-------|----------|----------|
| Admin | admin    | admin123 |
| Agent | agent    | agent123 |

---

## Part 1: Visitor (public side)

**1. Home page → Search properties** (FR-1)
> "This is the public part. Any visitor can browse the listings without logging in.
> Each card shows the asking price and the model's estimate."

**2. Filter** (FR-2): choose District = *Schwabing*… then reset, and try
Type = *Apartment*, Min rooms = *3*, Max price = *1000000* → **Search** (4 results).
> "The server builds the SQL query only from the filters that are filled in.
> The values are sent as parameters, so the search is safe from SQL injection.
> The filters are in the URL, so a search can be bookmarked."

Point at the coloured labels: *"7% above estimate"*, *"9% below estimate"*.

**3. Open a listing**: *Bright Altbau apartment near the university* (FR-3, FR-11)
> "The details page shows the asking price, € 940,000, next to the AI estimate,
> € 880,000, so the buyer can see at once that this flat is 7% above
> the model's value."

**4. Send an enquiry** (FR-5): go back to the search and open
*Townhouse close to the park* (Moosach).
> "This one is 9% below the estimate, maybe a good deal, so I contact the agent."

First click **Send enquiry** with an empty name and a wrong e-mail like `abc`:
> "The data is validated on the server, so wrong input gives a clear message,
> and what I typed is kept." (NFR-6, NFR-7)

Then fill in a name and e-mail correctly → **Send enquiry** → green message.

**5. Price estimate page** (FR-4): *Price estimate* in the menu.
Enter: Schwabing · Apartment · 80 m² · 3 rooms · 2005 → **Estimate price**.
> "This is the main technical part. The Random Forest model predicts the price
> per square metre from the five features, and the system multiplies it by the
> area." (≈ € 947,000, ≈ € 11,800 per m²)

Now change the district to **Perlach** and estimate again (≈ € 567,000):
> "Same flat, cheaper district, about € 380,000 less. The model has learned
> the location effect."

**5b. Market statistics**: *Statistics* in the menu.
> "This page shows what the model learned: the average price per m² in each
> district, which characteristics matter most (district about 71%), and the
> comparison of the two models. Random Forest is in use with 8.4% average error."

---

## Part 2: Agent (management side)

**6. Log in** (FR-6): first try a wrong password:
> "Wrong passwords are rejected with the same message for every case, so an
> attacker cannot find out which usernames exist. Passwords are stored as hashes."

Log in as **agent** → you land on **My listings**.
> "An agent only sees and can change their own listings. The admin sees all."

**7. Add a listing** (FR-7, FR-11): **+ Add property**. Fill in:
Title *Sunny flat near Westpark*, City *Munich*, District *Sendling*,
Type *Apartment*, Area *70*, Rooms *3*, Year *1995*.
> "While I type, the box on the right shows a suggested AI price (≈ € 591,000).
> This is a small JavaScript that asks the server's /estimate/api."

Enter an asking price, e.g. *599000* → **Save**. The new listing opens
with its estimate.

**8. Edit** (FR-8): **Edit** → change status to *Reserved* → **Save**.

**9. Enquiries** (FR-10): *Enquiries* in the menu.
> "Here is the enquiry I sent a minute ago as a visitor about the townhouse."
> (2 enquiries: yours and Lukas Schmidt's about the studio. The agent only sees
> enquiries about their own listings; the admin's 2 others are hidden.)

**10. Delete** (FR-9): *Manage listings* → **Delete** on the new listing →
confirm.
> "Delete only works with a POST request, so a link can never delete data.
> The listing's enquiries are deleted with it (ON DELETE CASCADE)."

**11. Permissions**: (optional) in the address bar open `/properties/1/edit`:
> "This listing belongs to the admin, so the agent gets 'Not allowed'."

---

## Part 3: The model and the tests (optional, Terminal)

```bash
source venv/bin/activate
python ml/train_model.py          # trains and compares the models (FR-12)
python -m unittest -v             # 31 automated tests, named after the FRs
```

Train output to point at:

| Model             | R²    | Mean abs. error | Mean % error |
|-------------------|-------|-----------------|--------------|
| Linear Regression | 0.959 | € 99,149        | 9.9%         |
| Random Forest     | 0.932 | € 99,314        | **8.4%** ← saved |

---

## Questions the committee may ask

**Where does the data come from?**
The dataset is synthetic: 500 Munich properties generated by
`ml/generate_dataset.py` from documented assumptions (price per m² per district,
type, building age, rooms, ±8% random noise). Real sale prices with all these
features are not freely available. Because of the noise, no model can be more
accurate than about 6% on this data.

**Why Random Forest?**
It had the lowest mean percentage error (8.4% vs 9.9%). It also handles
non-linear effects, such as old "Altbau" buildings being worth more than
1960s buildings, without these being programmed by hand.

**Linear Regression has the higher R². Why not choose it?**
R² is influenced most by the expensive properties. The mean percentage error
treats a cheap studio and an expensive penthouse equally, which matters more
to a buyer. On average Random Forest is closer.

**Why predict the price per m² and not the price?**
The price is roughly area × price per m², and the price per m² depends on
location, type and age, the way agents think. Predicting the total price
directly gave 13% error; per m² gave 8.4%.

**What is one-hot encoding?**
A model needs numbers. District and type are text, so each value becomes its own
0/1 column (for example `district_Schwabing = 1`).

**How do you know the model works on new properties?**
20% of the data was kept aside and never used for training; all scores are
measured on that test set.

**What happens if an unknown district is entered?**
The form only allows the 12 districts; the server also checks it. The encoder
uses `handle_unknown="ignore"` as an extra safety net.

**How is the system secured?**
Hashed passwords (PBKDF2-SHA256), signed session cookie, `login_required` on
management pages, owner/admin permission check on the server, parameterized SQL,
POST-only delete, open-redirect check after login.

**Why SQLite?**
Enough for a single agency and development; no server to install. Because all
SQL is in `app/db.py`, it can be replaced by PostgreSQL later in one place.

**What would you improve next?**
Train on real transaction data, add photos, let the agent mark enquiries as
answered, and move to PostgreSQL for production.
