from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash
import os

from database import get_db_connection, initialize_database



# =========================================================
# 1. APP CONFIGURATION
# =========================================================

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "smartshop-secret-key"
)

initialize_database()


# =========================================================
# 2. LOGIN
# =========================================================

@app.route("/", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form.get(
            "username",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        conn = get_db_connection()

        user = conn.execute(
            """
            SELECT *
            FROM users
            WHERE username = ?
            """,
            (username,)
        ).fetchone()

        conn.close()

        if user:

            try:

                password_correct = check_password_hash(
                    user["password"],
                    password
                )

            except Exception:

                password_correct = (
                    user["password"] == password
                )

            if password_correct:

                session["user_id"] = user["id"]

                session["username"] = user["username"]

                session["name"] = user["name"]

                session["role"] = user["role"]

                return redirect(
                    url_for("dashboard")
                )

        flash(
            "Invalid username or password.",
            "error"
        )

    return render_template(
        "login.html"
    )


# =========================================================
# 3. DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    conn = get_db_connection()

    # -----------------------------------------------------
    # TOTAL PRODUCTS
    # -----------------------------------------------------

    total_products = conn.execute(
        """
        SELECT COUNT(*)
        FROM products
        """
    ).fetchone()[0]

    # -----------------------------------------------------
    # TODAY'S SALES
    # -----------------------------------------------------

    today_sales = conn.execute(
        """
        SELECT
            COALESCE(
                SUM(total_amount),
                0
            )

        FROM bills

        WHERE DATE(created_at, 'localtime')
              =
              DATE('now', 'localtime')
        """
    ).fetchone()[0]

    # -----------------------------------------------------
    # TODAY'S BILLS
    # -----------------------------------------------------

    today_bills = conn.execute(
        """
        SELECT COUNT(*)

        FROM bills

        WHERE DATE(created_at, 'localtime')
              =
              DATE('now', 'localtime')
        """
    ).fetchone()[0]

    # -----------------------------------------------------
    # LOW STOCK PRODUCTS
    # -----------------------------------------------------

    low_stock_products = conn.execute(
        """
        SELECT *

        FROM products

        WHERE quantity <= minimum_stock

        ORDER BY quantity ASC
        """
    ).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",

        name=session.get(
            "name",
            ""
        ),

        role=session.get(
            "role",
            ""
        ),

        total_products=total_products,

        today_sales=today_sales,

        today_bills=today_bills,

        low_stock_products=low_stock_products
    )


# =========================================================
# 4. SALES REPORT
# =========================================================

@app.route("/sales")
def sales():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    # -----------------------------------------------------
    # DATE FILTERS
    # -----------------------------------------------------

    from_date = request.args.get(
        "from_date",
        ""
    ).strip()

    to_date = request.args.get(
        "to_date",
        ""
    ).strip()

    conn = get_db_connection()

    # =====================================================
    # BUILD FILTER FOR BILLS TABLE
    # =====================================================

    conditions = []

    params = []

    if from_date:

        conditions.append(
            "DATE(created_at) >= DATE(?)"
        )

        params.append(
            from_date
        )

    if to_date:

        conditions.append(
            "DATE(created_at) <= DATE(?)"
        )

        params.append(
            to_date
        )

    if conditions:

        where_clause = (
            "WHERE "
            + " AND ".join(
                conditions
            )
        )

    else:

        where_clause = ""

    # =====================================================
    # TOTAL SALES
    # =====================================================

    total_sales = conn.execute(
        f"""
        SELECT
            COALESCE(
                SUM(total_amount),
                0
            )

        FROM bills

        {where_clause}
        """,
        params
    ).fetchone()[0]

    # =====================================================
    # TOTAL BILLS
    # =====================================================

    total_bills = conn.execute(
        f"""
        SELECT COUNT(*)

        FROM bills

        {where_clause}
        """,
        params
    ).fetchone()[0]

    # =====================================================
    # DAILY SALES
    # =====================================================

    daily_sales = conn.execute(
        f"""
        SELECT

            DATE(created_at)
            AS sale_date,

            COUNT(*)
            AS bill_count,

            COALESCE(
                SUM(total_amount),
                0
            )
            AS total_sales

        FROM bills

        {where_clause}

        GROUP BY
            DATE(created_at)

        ORDER BY
            sale_date DESC
        """,
        params
    ).fetchall()

    # =====================================================
    # WEEKLY SALES
    # =====================================================

    weekly_sales = conn.execute(
        f"""
        SELECT

            strftime(
                '%Y-W%W',
                created_at
            )
            AS week,

            COUNT(*)
            AS bill_count,

            COALESCE(
                SUM(total_amount),
                0
            )
            AS total_sales

        FROM bills

        {where_clause}

        GROUP BY
            strftime(
                '%Y-W%W',
                created_at
            )

        ORDER BY
            week DESC
        """,
        params
    ).fetchall()

    # =====================================================
    # MONTHLY SALES
    # =====================================================

    monthly_sales = conn.execute(
        f"""
        SELECT

            strftime(
                '%Y-%m',
                created_at
            )
            AS month,

            COUNT(*)
            AS bill_count,

            COALESCE(
                SUM(total_amount),
                0
            )
            AS total_sales

        FROM bills

        {where_clause}

        GROUP BY
            strftime(
                '%Y-%m',
                created_at
            )

        ORDER BY
            month DESC
        """,
        params
    ).fetchall()

    # =====================================================
    # PREVIOUS SALES
    # =====================================================

    previous_sales = conn.execute(
        f"""
        SELECT

            id,

            customer_name,

            total_amount,

            created_at

        FROM bills

        {where_clause}

        ORDER BY
            created_at DESC
        """,
        params
    ).fetchall()

    # =====================================================
    # FILTER FOR BILL ITEMS + BILLS
    # =====================================================

    item_conditions = []

    item_params = []

    if from_date:

        item_conditions.append(
            "DATE(b.created_at) >= DATE(?)"
        )

        item_params.append(
            from_date
        )

    if to_date:

        item_conditions.append(
            "DATE(b.created_at) <= DATE(?)"
        )

        item_params.append(
            to_date
        )

    if item_conditions:

        item_where_clause = (
            "WHERE "
            + " AND ".join(
                item_conditions
            )
        )

    else:

        item_where_clause = ""

    # =====================================================
    # BEST-SELLING PRODUCTS
    # =====================================================

    best_selling_products = conn.execute(
        f"""
        SELECT

            bi.product_id,

            bi.product_name,

            SUM(
                bi.quantity
            )
            AS quantity_sold,

            COALESCE(
                SUM(bi.total),
                0
            )
            AS revenue

        FROM bill_items bi

        INNER JOIN bills b
            ON bi.bill_id = b.id

        {item_where_clause}

        GROUP BY
            bi.product_id,
            bi.product_name

        ORDER BY
            quantity_sold DESC,
            revenue DESC

        LIMIT 10
        """,
        item_params
    ).fetchall()

    # =====================================================
    # CATEGORY-WISE SALES
    # =====================================================

    category_sales = conn.execute(
        f"""
        SELECT

            COALESCE(
                NULLIF(
                    p.category,
                    ''
                ),
                'Uncategorized'
            )
            AS category,

            SUM(
                bi.quantity
            )
            AS quantity_sold,

            COALESCE(
                SUM(bi.total),
                0
            )
            AS revenue

        FROM bill_items bi

        INNER JOIN bills b
            ON bi.bill_id = b.id

        LEFT JOIN products p
            ON bi.product_id = p.id

        {item_where_clause}

        GROUP BY
            COALESCE(
                NULLIF(
                    p.category,
                    ''
                ),
                'Uncategorized'
            )

        ORDER BY
            revenue DESC
        """,
        item_params
    ).fetchall()

    # =====================================================
    # MONTHLY CHART DATA
    # =====================================================

    monthly_chart = []

    for row in reversed(
        monthly_sales
    ):

        monthly_chart.append({

            "label":
                row["month"],

            "value":
                float(
                    row["total_sales"]
                    or 0
                )
        })

    # =====================================================
    # BEST PRODUCT CHART DATA
    # =====================================================

    product_chart = []

    for row in best_selling_products:

        product_chart.append({

            "label":
                row["product_name"],

            "value":
                int(
                    row["quantity_sold"]
                    or 0
                )
        })

    # =====================================================
    # CATEGORY CHART DATA
    # =====================================================

    category_chart = []

    for row in category_sales:

        category_chart.append({

            "label":
                row["category"],

            "value":
                float(
                    row["revenue"]
                    or 0
                )
        })

    conn.close()

    # =====================================================
    # SEND DATA TO SALES.HTML
    # =====================================================

    return render_template(
        "sales.html",

        total_sales=total_sales,

        total_bills=total_bills,

        daily_sales=daily_sales,

        weekly_sales=weekly_sales,

        monthly_sales=monthly_sales,

        previous_sales=previous_sales,

        best_selling_products=
            best_selling_products,

        category_sales=
            category_sales,

        monthly_chart=
            monthly_chart,

        product_chart=
            product_chart,

        category_chart=
            category_chart,

        from_date=
            from_date,

        to_date=
            to_date
    )


# =========================================================
# 5. INVENTORY
# =========================================================

@app.route("/inventory")
def inventory():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    search = request.args.get(
        "search",
        ""
    ).strip()

    category = request.args.get(
        "category",
        ""
    ).strip()

    conn = get_db_connection()

    query = """
        SELECT *
        FROM products
        WHERE 1 = 1
    """

    params = []

    # -----------------------------------------------------
    # SEARCH
    # -----------------------------------------------------

    if search:

        query += """
            AND
            (
                name LIKE ?
                OR category LIKE ?
            )
        """

        params.extend([
            f"%{search}%",

            f"%{search}%"
        ])

    # -----------------------------------------------------
    # CATEGORY FILTER
    # -----------------------------------------------------

    if category:

        query += """
            AND category = ?
        """

        params.append(
            category
        )

    query += """
        ORDER BY name
    """

    products = conn.execute(
        query,
        params
    ).fetchall()

    categories = conn.execute(
        """
        SELECT DISTINCT
            category

        FROM products

        WHERE category IS NOT NULL

          AND category != ''

        ORDER BY
            category
        """
    ).fetchall()

    conn.close()

    return render_template(
        "inventory.html",

        products=products,

        categories=categories,

        search=search,

        selected_category=category
    )


# =========================================================
# 6. ADD PRODUCT
# =========================================================

@app.route(
    "/add-product",
    methods=["GET", "POST"]
)
def add_product():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if request.method == "POST":

        name = request.form.get(
            "name",
            ""
        ).strip()

        category = request.form.get(
            "category",
            ""
        ).strip()

        purchase_price = request.form.get(
            "purchase_price",
            "0"
        )

        selling_price = request.form.get(
            "selling_price",
            "0"
        )

        quantity = request.form.get(
            "quantity",
            "0"
        )

        minimum_stock = request.form.get(
            "minimum_stock",
            "5"
        )

        expiry_date = request.form.get(
            "expiry_date",
            ""
        ).strip()

        # -------------------------------------------------
        # VALIDATION
        # -------------------------------------------------

        if not name:

            flash(
                "Product name is required.",
                "error"
            )

            return redirect(
                url_for(
                    "add_product"
                )
            )

        try:

            purchase_price = float(
                purchase_price
            )

            selling_price = float(
                selling_price
            )

            quantity = int(
                quantity
            )

            minimum_stock = int(
                minimum_stock
            )

        except ValueError:

            flash(
                "Please enter valid product values.",
                "error"
            )

            return redirect(
                url_for(
                    "add_product"
                )
            )

        if (
            purchase_price < 0
            or selling_price < 0
        ):

            flash(
                "Prices cannot be negative.",
                "error"
            )

            return redirect(
                url_for(
                    "add_product"
                )
            )

        if quantity < 0:

            flash(
                "Quantity cannot be negative.",
                "error"
            )

            return redirect(
                url_for(
                    "add_product"
                )
            )

        if minimum_stock < 0:

            flash(
                "Minimum stock cannot be negative.",
                "error"
            )

            return redirect(
                url_for(
                    "add_product"
                )
            )

        # -------------------------------------------------
        # INSERT PRODUCT
        # -------------------------------------------------

        conn = get_db_connection()

        conn.execute(
            """
            INSERT INTO products
            (
                name,

                category,

                purchase_price,

                selling_price,

                quantity,

                minimum_stock,

                expiry_date
            )

            VALUES
            (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,

                category,

                purchase_price,

                selling_price,

                quantity,

                minimum_stock,

                expiry_date
            )
        )

        conn.commit()

        conn.close()

        flash(
            "Product added successfully.",
            "success"
        )

        return redirect(
            url_for(
                "inventory"
            )
        )

    return render_template(
        "add_product.html"
    )


# =========================================================
# 7. EDIT PRODUCT
# =========================================================

@app.route(
    "/edit-product/<int:product_id>"
)
def edit_product(product_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    conn = get_db_connection()

    product = conn.execute(
        """
        SELECT *
        FROM products
        WHERE id = ?
        """,
        (product_id,)
    ).fetchone()

    conn.close()

    if product is None:

        flash(
            "Product not found.",
            "error"
        )

        return redirect(
            url_for(
                "inventory"
            )
        )

    return render_template(
        "edit_product.html",
        product=product
    )


# =========================================================
# 8. UPDATE PRODUCT
# =========================================================

@app.route(
    "/update-product/<int:product_id>",
    methods=["POST"]
)
def update_product(product_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    name = request.form.get(
        "name",
        ""
    ).strip()

    category = request.form.get(
        "category",
        ""
    ).strip()

    purchase_price = request.form.get(
        "purchase_price",
        "0"
    )

    selling_price = request.form.get(
        "selling_price",
        "0"
    )

    quantity = request.form.get(
        "quantity",
        "0"
    )

    minimum_stock = request.form.get(
        "minimum_stock",
        "5"
    )

    expiry_date = request.form.get(
        "expiry_date",
        ""
    ).strip()

    if not name:

        flash(
            "Product name is required.",
            "error"
        )

        return redirect(
            url_for(
                "edit_product",
                product_id=product_id
            )
        )

    try:

        purchase_price = float(
            purchase_price
        )

        selling_price = float(
            selling_price
        )

        quantity = int(
            quantity
        )

        minimum_stock = int(
            minimum_stock
        )

    except ValueError:

        flash(
            "Please enter valid product values.",
            "error"
        )

        return redirect(
            url_for(
                "edit_product",
                product_id=product_id
            )
        )

    if (
        purchase_price < 0
        or selling_price < 0
        or quantity < 0
        or minimum_stock < 0
    ):

        flash(
            "Values cannot be negative.",
            "error"
        )

        return redirect(
            url_for(
                "edit_product",
                product_id=product_id
            )
        )

    conn = get_db_connection()

    conn.execute(
        """
        UPDATE products

        SET
            name = ?,

            category = ?,

            purchase_price = ?,

            selling_price = ?,

            quantity = ?,

            minimum_stock = ?,

            expiry_date = ?

        WHERE id = ?
        """,
        (
            name,

            category,

            purchase_price,

            selling_price,

            quantity,

            minimum_stock,

            expiry_date,

            product_id
        )
    )

    conn.commit()

    conn.close()

    flash(
        "Product updated successfully.",
        "success"
    )

    return redirect(
        url_for(
            "inventory"
        )
    )


# =========================================================
# 9. UPDATE STOCK
# =========================================================

@app.route(
    "/update-stock/<int:product_id>",
    methods=["GET", "POST"]
)
def update_stock(product_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    conn = get_db_connection()

    product = conn.execute(
        """
        SELECT *
        FROM products
        WHERE id = ?
        """,
        (product_id,)
    ).fetchone()

    conn.close()

    if product is None:

        flash(
            "Product not found.",
            "error"
        )

        return redirect(
            url_for(
                "inventory"
            )
        )

    if request.method == "POST":

        quantity = request.form.get(
            "quantity",
            ""
        )

        try:

            quantity = int(
                quantity
            )

        except (
            ValueError,
            TypeError
        ):

            flash(
                "Please enter a valid quantity.",
                "error"
            )

            return redirect(
                url_for(
                    "update_stock",
                    product_id=product_id
                )
            )

        if quantity < 0:

            flash(
                "Stock quantity cannot be negative.",
                "error"
            )

            return redirect(
                url_for(
                    "update_stock",
                    product_id=product_id
                )
            )

        conn = get_db_connection()

        conn.execute(
            """
            UPDATE products

            SET quantity = ?

            WHERE id = ?
            """,
            (
                quantity,

                product_id
            )
        )

        conn.commit()

        conn.close()

        flash(
            "Stock updated successfully.",
            "success"
        )

        return redirect(
            url_for(
                "inventory"
            )
        )

    return render_template(
        "update_stock.html",
        product=product
    )


# =========================================================
# 10. DELETE PRODUCT
# =========================================================

@app.route(
    "/delete-product/<int:product_id>"
)
def delete_product(product_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    conn = get_db_connection()

    conn.execute(
        """
        DELETE FROM products
        WHERE id = ?
        """,
        (product_id,)
    )

    conn.commit()

    conn.close()

    flash(
        "Product deleted successfully.",
        "success"
    )

    return redirect(
        url_for(
            "inventory"
        )
    )


# =========================================================
# 11. BILLING
# NO JAVASCRIPT
# =========================================================

@app.route(
    "/billing",
    methods=["GET", "POST"]
)
def billing():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    bill_items = session.get(
        "bill_items",
        []
    )

    selected_customer_id = session.get(
        "selected_customer_id"
    )

    if request.method == "POST":

        action = request.form.get(
            "action"
        )

        # =================================================
        # ADD PRODUCT
        # =================================================

        if action == "add":

            product_id = request.form.get(
                "product_id"
            )

            quantity = request.form.get(
                "quantity"
            )

            customer_id = request.form.get(
                "customer_id"
            )

            if not product_id:

                flash(
                    "Please select a product.",
                    "error"
                )

                return redirect(
                    url_for(
                        "billing"
                    )
                )

            try:

                quantity = int(
                    quantity
                )

            except (
                ValueError,
                TypeError
            ):

                flash(
                    "Invalid quantity.",
                    "error"
                )

                return redirect(
                    url_for(
                        "billing"
                    )
                )

            if quantity <= 0:

                flash(
                    "Quantity must be greater than 0.",
                    "error"
                )

                return redirect(
                    url_for(
                        "billing"
                    )
                )

            # Save customer
            if customer_id:

                session[
                    "selected_customer_id"
                ] = int(
                    customer_id
                )

            else:

                session.pop(
                    "selected_customer_id",
                    None
                )

            conn = get_db_connection()

            product = conn.execute(
                """
                SELECT *
                FROM products
                WHERE id = ?
                """,
                (product_id,)
            ).fetchone()

            conn.close()

            if product is None:

                flash(
                    "Product not found.",
                    "error"
                )

                return redirect(
                    url_for(
                        "billing"
                    )
                )

            if quantity > product["quantity"]:

                flash(
                    "Not enough stock available.",
                    "error"
                )

                return redirect(
                    url_for(
                        "billing"
                    )
                )

            existing_item = None

            for item in bill_items:

                if (
                    item["product_id"]
                    ==
                    int(product_id)
                ):

                    existing_item = item

                    break

            if existing_item:

                new_quantity = (
                    existing_item["quantity"]
                    +
                    quantity
                )

                if (
                    new_quantity
                    >
                    product["quantity"]
                ):

                    flash(
                        "Not enough stock available.",
                        "error"
                    )

                    return redirect(
                        url_for(
                            "billing"
                        )
                    )

                existing_item[
                    "quantity"
                ] = new_quantity

            else:

                bill_items.append({

                    "product_id":
                        int(
                            product["id"]
                        ),

                    "name":
                        product["name"],

                    "price":
                        float(
                            product[
                                "selling_price"
                            ]
                        ),

                    "quantity":
                        quantity
                })

            session[
                "bill_items"
            ] = bill_items

            session.modified = True

            return redirect(
                url_for(
                    "billing"
                )
            )

        # =================================================
        # REMOVE PRODUCT
        # =================================================

        elif action == "remove":

            remove_index = request.form.get(
                "remove_index"
            )

            try:

                remove_index = int(
                    remove_index
                )

                bill_items.pop(
                    remove_index
                )

                session[
                    "bill_items"
                ] = bill_items

                session.modified = True

            except (
                ValueError,
                IndexError,
                TypeError
            ):

                flash(
                    "Unable to remove item.",
                    "error"
                )

            return redirect(
                url_for(
                    "billing"
                )
            )

        # =================================================
        # CLEAR BILL
        # =================================================

        elif action == "clear":

            session.pop(
                "bill_items",
                None
            )

            session.pop(
                "selected_customer_id",
                None
            )

            return redirect(
                url_for(
                    "billing"
                )
            )

    # =====================================================
    # GRAND TOTAL
    # =====================================================

    grand_total = 0

    for item in bill_items:

        grand_total += (
            item["price"]
            *
            item["quantity"]
        )

    conn = get_db_connection()

    products = conn.execute(
        """
        SELECT *

        FROM products

        WHERE quantity > 0

        ORDER BY name
        """
    ).fetchall()

    customers = conn.execute(
        """
        SELECT *

        FROM customers

        ORDER BY name
        """
    ).fetchall()

    conn.close()

    return render_template(
        "billing.html",

        products=products,

        customers=customers,

        bill_items=bill_items,

        grand_total=grand_total,

        selected_customer_id=
            selected_customer_id
    )


# =========================================================
# 12. SAVE BILL
# =========================================================

@app.route(
    "/save-bill",
    methods=["POST"]
)
def save_bill():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    bill_items = session.get(
        "bill_items",
        []
    )

    customer_id = session.get(
        "selected_customer_id"
    )

    if not bill_items:

        flash(
            "Please add at least one product.",
            "error"
        )

        return redirect(
            url_for(
                "billing"
            )
        )

    conn = get_db_connection()

    try:

        customer_name = (
            "Walk-in Customer"
        )

        # -------------------------------------------------
        # CUSTOMER
        # -------------------------------------------------

        if customer_id:

            customer = conn.execute(
                """
                SELECT *

                FROM customers

                WHERE id = ?
                """,
                (customer_id,)
            ).fetchone()

            if customer:

                customer_name = (
                    customer["name"]
                )

        # -------------------------------------------------
        # CHECK STOCK AND TOTAL
        # -------------------------------------------------

        grand_total = 0

        for item in bill_items:

            product = conn.execute(
                """
                SELECT *

                FROM products

                WHERE id = ?
                """,
                (
                    item[
                        "product_id"
                    ],
                )
            ).fetchone()

            if product is None:

                raise Exception(
                    "A product in this bill no longer exists."
                )

            if (
                item["quantity"]
                >
                product["quantity"]
            ):

                raise Exception(
                    f"Not enough stock for "
                    f"{product['name']}."
                )

            item_total = (
                product[
                    "selling_price"
                ]
                *
                item["quantity"]
            )

            grand_total += item_total

        # -------------------------------------------------
        # CREATE BILL
        # -------------------------------------------------

        cursor = conn.execute(
            """
            INSERT INTO bills
            (
                customer_name,

                total_amount
            )

            VALUES (?, ?)
            """,
            (
                customer_name,

                grand_total
            )
        )

        bill_id = cursor.lastrowid

        # -------------------------------------------------
        # ADD BILL ITEMS + REDUCE STOCK
        # -------------------------------------------------

        for item in bill_items:

            product = conn.execute(
                """
                SELECT *

                FROM products

                WHERE id = ?
                """,
                (
                    item[
                        "product_id"
                    ],
                )
            ).fetchone()

            item_total = (
                product[
                    "selling_price"
                ]
                *
                item["quantity"]
            )

            conn.execute(
                """
                INSERT INTO bill_items
                (
                    bill_id,

                    product_id,

                    product_name,

                    quantity,

                    price,

                    total
                )

                VALUES
                (?, ?, ?, ?, ?, ?)
                """,
                (
                    bill_id,

                    product["id"],

                    product["name"],

                    item["quantity"],

                    product[
                        "selling_price"
                    ],

                    item_total
                )
            )

            conn.execute(
                """
                UPDATE products

                SET quantity =
                    quantity - ?

                WHERE id = ?
                """,
                (
                    item[
                        "quantity"
                    ],

                    product["id"]
                )
            )

        conn.commit()

        # -------------------------------------------------
        # CLEAR CURRENT BILL
        # -------------------------------------------------

        session.pop(
            "bill_items",
            None
        )

        session.pop(
            "selected_customer_id",
            None
        )

        flash(
            "Bill saved successfully.",
            "success"
        )

        return redirect(
            url_for(
                "view_bill",
                bill_id=bill_id
            )
        )

    except Exception as e:

        conn.rollback()

        flash(
            str(e),
            "error"
        )

        return redirect(
            url_for(
                "billing"
            )
        )

    finally:

        conn.close()


# =========================================================
# 13. BILL HISTORY
# =========================================================

@app.route("/bill-history")
def bill_history():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    conn = get_db_connection()

    bills = conn.execute(
        """
        SELECT *

        FROM bills

        ORDER BY
            created_at DESC
        """
    ).fetchall()

    conn.close()

    return render_template(
        "bill_history.html",
        bills=bills
    )


# =========================================================
# 14. VIEW BILL
# =========================================================

@app.route(
    "/view-bill/<int:bill_id>"
)
def view_bill(bill_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    conn = get_db_connection()

    bill = conn.execute(
        """
        SELECT *

        FROM bills

        WHERE id = ?
        """,
        (bill_id,)
    ).fetchone()

    bill_items = conn.execute(
        """
        SELECT *

        FROM bill_items

        WHERE bill_id = ?

        ORDER BY id
        """,
        (bill_id,)
    ).fetchall()

    conn.close()

    if bill is None:

        flash(
            "Bill not found.",
            "error"
        )

        return redirect(
            url_for(
                "bill_history"
            )
        )

    return render_template(
        "view_bill.html",

        bill=bill,

        bill_items=bill_items
    )


# =========================================================
# 15. CUSTOMERS
# =========================================================

@app.route("/customers")
def customers():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    search = request.args.get(
        "search",
        ""
    ).strip()

    conn = get_db_connection()

    if search:

        customers = conn.execute(
            """
            SELECT *

            FROM customers

            WHERE
                name LIKE ?

                OR phone LIKE ?

                OR email LIKE ?

            ORDER BY name
            """,
            (
                f"%{search}%",

                f"%{search}%",

                f"%{search}%"
            )
        ).fetchall()

    else:

        customers = conn.execute(
            """
            SELECT *

            FROM customers

            ORDER BY name
            """
        ).fetchall()

    conn.close()

    return render_template(
        "customers.html",

        customers=customers,

        search=search
    )


# =========================================================
# 16. ADD CUSTOMER
# =========================================================

@app.route(
    "/add-customer",
    methods=["GET", "POST"]
)
def add_customer():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    if request.method == "POST":

        name = request.form.get(
            "name",
            ""
        ).strip()

        phone = request.form.get(
            "phone",
            ""
        ).strip()

        email = request.form.get(
            "email",
            ""
        ).strip()

        address = request.form.get(
            "address",
            ""
        ).strip()

        if not name:

            flash(
                "Customer name is required.",
                "error"
            )

            return redirect(
                url_for(
                    "add_customer"
                )
            )

        conn = get_db_connection()

        conn.execute(
            """
            INSERT INTO customers
            (
                name,

                phone,

                email,

                address
            )

            VALUES (?, ?, ?, ?)
            """,
            (
                name,

                phone,

                email,

                address
            )
        )

        conn.commit()

        conn.close()

        flash(
            "Customer added successfully.",
            "success"
        )

        return redirect(
            url_for(
                "customers"
            )
        )

    return render_template(
        "add_customer.html"
    )


# =========================================================
# 17. EDIT CUSTOMER
# =========================================================

@app.route(
    "/edit-customer/<int:customer_id>"
)
def edit_customer(customer_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    conn = get_db_connection()

    customer = conn.execute(
        """
        SELECT *

        FROM customers

        WHERE id = ?
        """,
        (customer_id,)
    ).fetchone()

    conn.close()

    if customer is None:

        flash(
            "Customer not found.",
            "error"
        )

        return redirect(
            url_for(
                "customers"
            )
        )

    return render_template(
        "edit_customer.html",

        customer=customer
    )


# =========================================================
# 18. UPDATE CUSTOMER
# =========================================================

@app.route(
    "/update-customer/<int:customer_id>",
    methods=["POST"]
)
def update_customer(customer_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    name = request.form.get(
        "name",
        ""
    ).strip()

    phone = request.form.get(
        "phone",
        ""
    ).strip()

    email = request.form.get(
        "email",
        ""
    ).strip()

    address = request.form.get(
        "address",
        ""
    ).strip()

    if not name:

        flash(
            "Customer name is required.",
            "error"
        )

        return redirect(
            url_for(
                "edit_customer",
                customer_id=customer_id
            )
        )

    conn = get_db_connection()

    conn.execute(
        """
        UPDATE customers

        SET
            name = ?,

            phone = ?,

            email = ?,

            address = ?

        WHERE id = ?
        """,
        (
            name,

            phone,

            email,

            address,

            customer_id
        )
    )

    conn.commit()

    conn.close()

    flash(
        "Customer updated successfully.",
        "success"
    )

    return redirect(
        url_for(
            "customers"
        )
    )


# =========================================================
# 19. CUSTOMER PURCHASE HISTORY
# =========================================================

@app.route(
    "/customer-history/<int:customer_id>"
)
def customer_history(customer_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    conn = get_db_connection()

    customer = conn.execute(
        """
        SELECT *

        FROM customers

        WHERE id = ?
        """,
        (customer_id,)
    ).fetchone()

    if customer is None:

        conn.close()

        flash(
            "Customer not found.",
            "error"
        )

        return redirect(
            url_for(
                "customers"
            )
        )

    bills = conn.execute(
        """
        SELECT *

        FROM bills

        WHERE customer_name = ?

        ORDER BY
            created_at DESC
        """,
        (
            customer["name"],
        )
    ).fetchall()

    total_purchase = 0

    for bill in bills:

        total_purchase += (
            bill[
                "total_amount"
            ]
            or 0
        )

    conn.close()

    return render_template(
        "customer_history.html",

        customer=customer,

        bills=bills,

        total_purchase=
            total_purchase
    )


# =========================================================
# 20. DELETE CUSTOMER
# =========================================================

@app.route(
    "/delete-customer/<int:customer_id>"
)
def delete_customer(customer_id):

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    conn = get_db_connection()

    conn.execute(
        """
        DELETE FROM customers

        WHERE id = ?
        """,
        (customer_id,)
    )

    conn.commit()

    conn.close()

    flash(
        "Customer deleted successfully.",
        "success"
    )

    return redirect(
        url_for(
            "customers"
        )
    )


# =========================================================
# 21. LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(
        url_for(
            "login"
        )
    )


# =========================================================
# 22. RUN APPLICATION
# =========================================================

if __name__ == "__main__":

    app.run(

        host="0.0.0.0",

        port=int(
            os.environ.get(
                "PORT",
                5000
            )
        ),

        debug=False
    )