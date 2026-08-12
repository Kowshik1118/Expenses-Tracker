from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from database import (
    get_connection,
    create_database
)

from functools import wraps

from datetime import date


app = Flask(__name__)


app.secret_key = "expenses-tracker-demo-secret-key"


create_database()


# ==================================================
# LOGIN REQUIRED
# ==================================================

def login_required(f):

    @wraps(f)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:

            return redirect(
                url_for("login")
            )

        return f(*args, **kwargs)

    return wrapper


# ==================================================
# GET BUDGET STATUS
# ==================================================

def get_budget_status(con, user_id):

    user = con.execute(
        """
        SELECT monthly_limit,
               warning_percent
        FROM users
        WHERE id=?
        """,
        (user_id,)
    ).fetchone()


    limit = float(
        user["monthly_limit"] or 10000
    )


    warning_percent = int(
        user["warning_percent"] or 80
    )


    month_total = float(

        con.execute(
            """
            SELECT COALESCE(
                SUM(amount), 0
            ) AS total

            FROM expenses

            WHERE user_id=?

            AND strftime(
                '%Y-%m',
                expense_date
            )

            =
            strftime(
                '%Y-%m',
                'now'
            )
            """,

            (user_id,)

        ).fetchone()["total"]

    )


    percent = (

        month_total / limit * 100

    ) if limit > 0 else 0


    remaining = max(

        limit - month_total,

        0

    )


    # ------------------------------
    # SAFE
    # ------------------------------

    if percent < warning_percent:

        level = "safe"

        message = (

            f"✅ You have ₹"
            f"{remaining:,.2f}"
            f" left in your monthly budget."

        )


    # ------------------------------
    # WARNING
    # ------------------------------

    elif percent < 100:

        level = "warning"

        message = (

            f"⚠️ You have used "
            f"{percent:.0f}% of your "
            f"monthly budget. "
            f"Watch your spending."

        )


    # ------------------------------
    # DANGER
    # ------------------------------

    else:

        level = "danger"

        message = (

            "🚨 Monthly limit exceeded! "
            "Avoid unnecessary expenses."

        )


    return {

        "limit": limit,

        "warning_percent":
            warning_percent,

        "month_total":
            month_total,

        "percent":
            percent,

        "remaining":
            remaining,

        "level":
            level,

        "message":
            message
    }


# ==================================================
# HOME
# ==================================================

@app.route("/")
def home():

    if "user_id" in session:

        return redirect(
            url_for("dashboard")
        )

    return redirect(
        url_for("login")
    )


# ==================================================
# LOGIN
# ==================================================

@app.route(
    "/login",
    methods=["GET", "POST"]
)
def login():

    if request.method == "POST":

        email = request.form.get(
            "email",
            ""
        ).strip().lower()


        password = request.form.get(
            "password",
            ""
        )


        con = get_connection()


        user = con.execute(
            """
            SELECT *
            FROM users
            WHERE email=?
            """,
            (email,)
        ).fetchone()


        con.close()


        if (
            user
            and check_password_hash(
                user["password"],
                password
            )
        ):

            session.clear()


            session["user_id"] = user["id"]


            session["user_name"] = user["name"]


            return redirect(
                url_for("dashboard")
            )


        return render_template(
            "login.html",
            error="Invalid email or password."
        )


    return render_template(
        "login.html"
    )


# ==================================================
# SIGNUP
# ==================================================

@app.route(
    "/signup",
    methods=["GET", "POST"]
)
def signup():

    if request.method == "POST":

        name = request.form.get(
            "name",
            ""
        ).strip()


        email = request.form.get(
            "email",
            ""
        ).strip().lower()


        password = request.form.get(
            "password",
            ""
        )


        confirm = request.form.get(
            "confirm_password",
            ""
        )


        if (
            not name
            or not email
            or not password
        ):

            return render_template(
                "signup.html",
                error="Please fill all fields."
            )


        if password != confirm:

            return render_template(
                "signup.html",
                error="Passwords do not match."
            )


        if len(password) < 6:

            return render_template(
                "signup.html",
                error=(
                    "Password must be at least "
                    "6 characters."
                )
            )


        con = get_connection()


        try:

            con.execute(
                """
                INSERT INTO users
                (
                    name,
                    email,
                    password
                )

                VALUES (?, ?, ?)
                """,

                (
                    name,
                    email,
                    generate_password_hash(
                        password
                    )
                )
            )


            con.commit()


        except Exception:

            con.close()


            return render_template(
                "signup.html",
                error=(
                    "Email is already registered."
                )
            )


        con.close()


        return redirect(
            url_for("login")
        )


    return render_template(
        "signup.html"
    )


# ==================================================
# LOGOUT
# ==================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(
        url_for("login")
    )


# ==================================================
# SAVE BUDGET LIMIT
# ==================================================

@app.route(
    "/budget",
    methods=["POST"]
)
@login_required
def budget():

    try:

        monthly_limit = float(
            request.form.get(
                "monthly_limit",
                "10000"
            )
        )


        warning_percent = int(
            request.form.get(
                "warning_percent",
                "80"
            )
        )


        if monthly_limit <= 0:

            raise ValueError


        if (
            warning_percent < 1
            or warning_percent > 100
        ):

            raise ValueError


    except ValueError:

        flash(
            "Please enter a valid budget and warning percentage.",
            "error"
        )


        return redirect(
            url_for("dashboard")
        )


    con = get_connection()


    con.execute(
        """
        UPDATE users

        SET monthly_limit=?,
            warning_percent=?

        WHERE id=?
        """,

        (
            monthly_limit,
            warning_percent,
            session["user_id"]
        )
    )


    con.commit()

    con.close()


    flash(

        f"🎯 Monthly limit saved: "
        f"₹{monthly_limit:,.2f}. "
        f"Warning reminder starts at "
        f"{warning_percent}%.",

        "success"
    )


    return redirect(
        url_for("dashboard")
    )


# ==================================================
# DASHBOARD
# ==================================================

@app.route("/dashboard")
@login_required
def dashboard():

    con = get_connection()


    expenses = con.execute(
        """
        SELECT *

        FROM expenses

        WHERE user_id=?

        ORDER BY
            expense_date DESC,
            id DESC
        """,

        (
            session["user_id"],
        )
    ).fetchall()


    total = con.execute(
        """
        SELECT COALESCE(
            SUM(amount),
            0
        ) total

        FROM expenses

        WHERE user_id=?
        """,

        (
            session["user_id"],
        )
    ).fetchone()["total"]


    month = con.execute(
        """
        SELECT COALESCE(
            SUM(amount),
            0
        ) total

        FROM expenses

        WHERE user_id=?

        AND strftime(
            '%Y-%m',
            expense_date
        )

        = strftime(
            '%Y-%m',
            'now'
        )
        """,

        (
            session["user_id"],
        )
    ).fetchone()["total"]


    categories = con.execute(
        """
        SELECT
            category,
            SUM(amount) total

        FROM expenses

        WHERE user_id=?

        GROUP BY category

        ORDER BY total DESC
        """,

        (
            session["user_id"],
        )
    ).fetchall()


    budget_status = get_budget_status(
        con,
        session["user_id"]
    )


    con.close()


    return render_template(

        "dashboard.html",

        expenses=expenses,

        total=total,

        month=month,

        categories=categories,

        budget=budget_status,

        user_name=session["user_name"]

    )


# ==================================================
# ADD EXPENSE
# ==================================================

@app.route(
    "/add",
    methods=["GET", "POST"]
)
@login_required
def add_expense():

    if request.method == "POST":

        title = request.form.get(
            "title",
            ""
        ).strip()


        amount_text = request.form.get(
            "amount",
            ""
        )


        category = request.form.get(
            "category",
            "Other"
        )


        expense_date = request.form.get(
            "expense_date",
            str(date.today())
        )


        note = request.form.get(
            "note",
            ""
        ).strip()


        try:

            amount = float(
                amount_text
            )


            if amount <= 0:

                raise ValueError


        except ValueError:

            return render_template(
                "add_expense.html",
                error="Enter a valid amount.",
                today=str(date.today())
            )


        if not title:

            return render_template(
                "add_expense.html",
                error="Enter an expense title.",
                today=str(date.today())
            )


        con = get_connection()


        # Get budget BEFORE adding expense

        budget_before = get_budget_status(
            con,
            session["user_id"]
        )


        projected = (
            budget_before["month_total"]
            + amount
        )


        # Save expense

        con.execute(
            """
            INSERT INTO expenses
            (
                user_id,
                title,
                amount,
                category,
                expense_date,
                note
            )

            VALUES (?, ?, ?, ?, ?, ?)
            """,

            (
                session["user_id"],
                title,
                amount,
                category,
                expense_date,
                note
            )
        )


        con.commit()


        # ------------------------------
        # EXTRA EXPENSE
        # ------------------------------

        if projected > budget_before["limit"]:

            extra = (
                projected
                - budget_before["limit"]
            )


            flash(

                f"🚨 Extra expense reminder: "
                f"this purchase pushed you "
                f"₹{extra:,.2f} over your "
                f"monthly limit.",

                "danger"
            )


        # ------------------------------
        # WARNING
        # ------------------------------

        elif (
            projected
            >=
            budget_before["limit"]
            *
            budget_before["warning_percent"]
            / 100
        ):

            flash(

                f"⚠️ Spending warning: "
                f"you have reached "
                f"{projected / budget_before['limit'] * 100:.0f}% "
                f"of your monthly limit.",

                "warning"
            )


        else:

            flash(
                "✅ Expense added successfully.",
                "success"
            )


        con.close()


        return redirect(
            url_for("dashboard")
        )


    return render_template(
        "add_expense.html",
        today=str(date.today())
    )


# ==================================================
# EDIT EXPENSE
# ==================================================

@app.route(
    "/edit/<int:id>",
    methods=["GET", "POST"]
)
@login_required
def edit_expense(id):

    con = get_connection()


    expense = con.execute(
        """
        SELECT *

        FROM expenses

        WHERE id=?

        AND user_id=?
        """,

        (
            id,
            session["user_id"]
        )
    ).fetchone()


    if not expense:

        con.close()

        return "Expense not found", 404


    if request.method == "POST":

        title = request.form.get(
            "title",
            ""
        ).strip()


        amount_text = request.form.get(
            "amount",
            ""
        )


        category = request.form.get(
            "category",
            "Other"
        )


        expense_date = request.form.get(
            "expense_date",
            str(date.today())
        )


        note = request.form.get(
            "note",
            ""
        ).strip()


        try:

            amount = float(
                amount_text
            )


            if amount <= 0:

                raise ValueError


        except ValueError:

            con.close()


            return render_template(
                "edit_expense.html",
                expense=expense,
                error="Enter a valid amount."
            )


        con.execute(
            """
            UPDATE expenses

            SET
                title=?,
                amount=?,
                category=?,
                expense_date=?,
                note=?

            WHERE id=?

            AND user_id=?
            """,

            (
                title,
                amount,
                category,
                expense_date,
                note,
                id,
                session["user_id"]
            )
        )


        con.commit()

        con.close()


        flash(
            "✏️ Expense updated successfully.",
            "success"
        )


        return redirect(
            url_for("dashboard")
        )


    con.close()


    return render_template(
        "edit_expense.html",
        expense=expense
    )


# ==================================================
# DELETE EXPENSE
# ==================================================

@app.route(
    "/delete/<int:id>",
    methods=["POST"]
)
@login_required
def delete_expense(id):

    con = get_connection()


    con.execute(
        """
        DELETE FROM expenses

        WHERE id=?

        AND user_id=?
        """,

        (
            id,
            session["user_id"]
        )
    )


    con.commit()

    con.close()


    flash(
        "🗑️ Expense deleted.",
        "success"
    )


    return redirect(
        url_for("dashboard")
    )


# ==================================================
# RUN
# ==================================================

if __name__ == "__main__":

    app.run(

        debug=True,

        host="0.0.0.0",

        port=5000,

        use_reloader=False

    )