import os
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = 'super_secure_feedme_key'
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'feedme_v2.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- MODELS ---

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    allergies = db.Column(db.String(200), default="")

class FoodItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    category = db.Column(db.String(50))
    ingredients = db.Column(db.String(200))
    price = db.Column(db.Float)
    image_url = db.Column(db.String(200))

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    items_json = db.Column(db.Text)
    total_price = db.Column(db.Float)
    status = db.Column(db.String(20), default="saved")  # saved, ordered

# --- LOGIC HELPERS ---

def get_safety_status(item_ingredients, user_allergies):
    if not user_allergies: return "SAFE"
    allergies = [a.strip().lower() for a in user_allergies.split(',')]
    ingredients = [i.strip().lower() for i in item_ingredients.split(',')]
    for a in allergies:
        if a in ingredients: return "DANGER"
    return "SAFE"

# --- ROUTES ---

@app.route('/')
def home():
    if 'user_id' not in session: return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    menu = FoodItem.query.all()
    for item in menu:
        item.status = get_safety_status(item.ingredients, user.allergies)
    return render_template('dashboard.html', user=user, menu=menu)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        hashed_pw = generate_password_hash(request.form['password'], method='pbkdf2:sha256')
        new_user = User(
            username=request.form['username'], 
            password=hashed_pw,
            allergies=request.form['allergies']
        )
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password, request.form['password']):
            session['user_id'] = user.id
            return redirect(url_for('home'))
    return render_template('login.html')

@app.route('/build/<int:item_id>', methods=['GET', 'POST'])
def build_order(item_id):
    item = FoodItem.query.get_or_404(item_id)
    ingredients = [i.strip() for i in item.ingredients.split(',')]
    if request.method == 'POST':
        selected = request.form.getlist('ingredients')
        removed_count = len(ingredients) - len(selected)
        final_price = item.price - (removed_count * 0.50)
        new_order = Order(
            user_id=session['user_id'],
            items_json=f"{item.name} ({', '.join(selected)})",
            total_price=final_price
        )
        db.session.add(new_order)
        db.session.commit()
        return redirect(url_for('view_orders'))
    return render_template('build.html', item=item, ingredients=ingredients)

@app.route('/orders')
def view_orders():
    user_orders = Order.query.filter_by(user_id=session['user_id'], status='saved').all()
    return render_template('orders.html', orders=user_orders)

@app.route('/edit_order/<int:order_id>', methods=['GET', 'POST'])
def edit_order(order_id):
    order = Order.query.get_or_404(order_id)
    item_name = order.items_json.split(' (')[0]
    item = FoodItem.query.filter_by(name=item_name).first()
    
    if not item:
        return "Original item not found.", 404

    all_ingredients = [i.strip() for i in item.ingredients.split(',')]
    try:
        current_selected = order.items_json.split('(')[1].replace(')', '').split(', ')
    except:
        current_selected = all_ingredients

    if request.method == 'POST':
        selected = request.form.getlist('ingreds')
        removed_count = len(all_ingredients) - len(selected)
        final_price = item.price - (removed_count * 0.50)
        order.items_json = f"{item.name} ({', '.join(selected)})"
        order.total_price = final_price
        db.session.commit()
        return redirect(url_for('view_orders'))
        
    return render_template('edit_order.html', order=order, all_ingredients=all_ingredients, current_selected=current_selected)

@app.route('/delete_order/<int:id>')
def delete_order(id):
    order = Order.query.get_or_404(id)
    db.session.delete(order)
    db.session.commit()
    return redirect(url_for('view_orders'))

@app.route('/finish_order', methods=['POST'])
def finish_order():
    user_orders = Order.query.filter_by(user_id=session['user_id'], status='saved').all()
    for order in user_orders:
        order.status = 'ordered'
    db.session.commit()
    flash('Order completed successfully!', 'success')
    return redirect(url_for('view_orders'))

# --- LOGOUT ROUTE ---
@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('You have been logged out.', 'info') # Added flash message
    return redirect(url_for('login'))

# THE START BLOCK - MUST BE AT THE VERY BOTTOM
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if not FoodItem.query.first():
            # Burgers
            db.session.add(FoodItem(name="Classic Burger", category="Burgers", ingredients="Beef, Cheese, Onion, Lettuce, Bun", price=10.0, image_url="https://images.unsplash.com/photo-1568901339351-630c302ee61e?w=600"))
            db.session.add(FoodItem(name="Cheeseburger", category="Burgers", ingredients="Beef, Cheddar Cheese, Pickles, Onion, Bun", price=11.0, image_url="https://images.unsplash.com/photo-1572802419294-6e0e81c529c8?w=500"))
            db.session.add(FoodItem(name="Bacon Burger", category="Burgers", ingredients="Beef, Bacon, Cheese, Lettuce, Tomato, Bun", price=12.5, image_url="https://images.unsplash.com/photo-1544373192-2c5d0ec73b7c?w=500"))
            db.session.add(FoodItem(name="Veggie Burger", category="Burgers", ingredients="Veggie Patty, Lettuce, Tomato, Onion, Bun", price=9.5, image_url="https://images.unsplash.com/photo-1525221411413-272a90c77db0?w=500"))
            db.session.add(FoodItem(name="Mushroom Swiss Burger", category="Burgers", ingredients="Beef, Mushrooms, Swiss Cheese, Onion, Bun", price=13.0, image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500"))
            db.session.add(FoodItem(name="BBQ Burger", category="Burgers", ingredients="Beef, BBQ Sauce, Onion Rings, Cheddar, Bun", price=12.0, image_url="https://images.unsplash.com/photo-1568901393947-1d09a3097756?w=500"))
            db.session.add(FoodItem(name="Fish Burger", category="Burgers", ingredients="Fish Fillet, Tartar Sauce, Lettuce, Bun", price=11.0, image_url="https://images.unsplash.com/photo-1594212699910-92f05794535d?w=500"))
            
            # Pizzas
            db.session.add(FoodItem(name="Margherita Pizza", category="Pizzas", ingredients="Tomato Sauce, Mozzarella, Basil, Crust", price=12.0, image_url="https://images.unsplash.com/photo-1513104890138-7c749659a591?w=500"))
            db.session.add(FoodItem(name="Pepperoni Pizza", category="Pizzas", ingredients="Tomato Sauce, Mozzarella, Pepperoni, Crust", price=14.0, image_url="https://images.unsplash.com/photo-1593560708920-61dd98c46a4e?w=500"))
            db.session.add(FoodItem(name="Hawaiian Pizza", category="Pizzas", ingredients="Tomato Sauce, Mozzarella, Ham, Pineapple, Crust", price=13.5, image_url="https://images.unsplash.com/photo-1590947132387-155cc02f3212?w=500"))
            db.session.add(FoodItem(name="Supreme Pizza", category="Pizzas", ingredients="Tomato Sauce, Mozzarella, Pepperoni, Sausage, Peppers, Onions, Mushrooms, Crust", price=16.0, image_url="https://images.unsplash.com/photo-1574071318508-1cdbab80d002?w=500"))
            db.session.add(FoodItem(name="Veggie Pizza", category="Pizzas", ingredients="Tomato Sauce, Mozzarella, Mushrooms, Peppers, Onions, Olives, Crust", price=13.0, image_url="https://images.unsplash.com/photo-1517686469429-8bdb88b9f907?w=500"))
            db.session.add(FoodItem(name="Meat Lovers Pizza", category="Pizzas", ingredients="Tomato Sauce, Mozzarella, Pepperoni, Sausage, Bacon, Ham, Crust", price=17.0, image_url="https://images.unsplash.com/photo-1593560708920-61dd98c46a4e?w=500"))
            db.session.add(FoodItem(name="White Pizza", category="Pizzas", ingredients="Ricotta, Mozzarella, Garlic, Spinach, Crust", price=14.0, image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500"))
            
            # Salads
            db.session.add(FoodItem(name="Caesar Salad", category="Salads", ingredients="Romaine Lettuce, Croutons, Parmesan, Caesar Dressing", price=8.5, image_url="https://images.unsplash.com/photo-1546793665-c74683f339c1?w=500"))
            db.session.add(FoodItem(name="Greek Salad", category="Salads", ingredients="Lettuce, Tomatoes, Cucumbers, Feta, Olives, Red Onions", price=9.0, image_url="https://images.unsplash.com/photo-1541592106381-b31e9677c0e5?w=500"))
            db.session.add(FoodItem(name="Cobb Salad", category="Salads", ingredients="Lettuce, Chicken, Bacon, Eggs, Avocado, Cheese, Tomatoes", price=11.0, image_url="https://images.unsplash.com/photo-1541592106381-b31e9677c0e5?w=500"))
            db.session.add(FoodItem(name="Caprese Salad", category="Salads", ingredients="Tomatoes, Mozzarella, Basil, Balsamic Glaze", price=8.0, image_url="https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=500"))
            db.session.add(FoodItem(name="Chicken Caesar Salad", category="Salads", ingredients="Romaine Lettuce, Grilled Chicken, Croutons, Parmesan, Caesar Dressing", price=10.5, image_url="https://images.unsplash.com/photo-1546793665-c74683f339c1?w=500"))
            db.session.add(FoodItem(name="Asian Chicken Salad", category="Salads", ingredients="Mixed Greens, Chicken, Mandarins, Almonds, Sesame Dressing", price=10.0, image_url="https://images.unsplash.com/photo-1546793665-c74683f339c1?w=500"))
            
            # Pasta
            db.session.add(FoodItem(name="Spaghetti Bolognese", category="Pasta", ingredients="Spaghetti, Ground Beef, Tomato Sauce, Parmesan", price=12.0, image_url="https://images.unsplash.com/photo-1552539618-7eec736633a0?w=500"))
            db.session.add(FoodItem(name="Fettuccine Alfredo", category="Pasta", ingredients="Fettuccine, Cream, Parmesan, Butter", price=11.5, image_url="https://images.unsplash.com/photo-1619566636858-adf25b336497?w=500"))
            db.session.add(FoodItem(name="Penne Arrabbiata", category="Pasta", ingredients="Penne, Tomato Sauce, Garlic, Chili Flakes", price=11.0, image_url="https://images.unsplash.com/photo-1551183053-bf91a1d81141?w=500"))
            db.session.add(FoodItem(name="Lasagna", category="Pasta", ingredients="Pasta Sheets, Ground Beef, Ricotta, Mozzarella, Tomato Sauce", price=13.0, image_url="https://images.unsplash.com/photo-1594381898498-49f51818c4e1?w=500"))
            db.session.add(FoodItem(name="Ravioli", category="Pasta", ingredients="Ravioli, Ricotta, Spinach, Tomato Sauce", price=11.5, image_url="https://images.unsplash.com/photo-1545093353-50e51818c4e1?w=500"))
            db.session.add(FoodItem(name="Pesto Pasta", category="Pasta", ingredients="Pasta, Basil Pesto, Pine Nuts, Parmesan", price=12.0, image_url="https://images.unsplash.com/photo-1551183053-bf91a1d81141?w=500"))
            
            # Sandwiches
            db.session.add(FoodItem(name="Club Sandwich", category="Sandwiches", ingredients="Turkey, Bacon, Lettuce, Tomato, Mayo, Bread", price=9.5, image_url="https://images.unsplash.com/photo-1525221411413-272a90c77db0?w=500"))
            db.session.add(FoodItem(name="BLT", category="Sandwiches", ingredients="Bacon, Lettuce, Tomato, Mayo, Bread", price=8.5, image_url="https://images.unsplash.com/photo-1525221411413-272a90c77db0?w=500"))
            db.session.add(FoodItem(name="Turkey Sandwich", category="Sandwiches", ingredients="Turkey, Cheese, Lettuce, Tomato, Bread", price=9.0, image_url="https://images.unsplash.com/photo-1525221411413-272a90c77db0?w=500"))
            db.session.add(FoodItem(name="Ham & Cheese", category="Sandwiches", ingredients="Ham, Cheese, Mustard, Bread", price=8.0, image_url="https://images.unsplash.com/photo-1525221411413-272a90c77db0?w=500"))
            db.session.add(FoodItem(name="Veggie Wrap", category="Sandwiches", ingredients="Hummus, Lettuce, Tomatoes, Cucumbers, Peppers, Tortilla", price=7.5, image_url="https://images.unsplash.com/photo-1525221411413-272a90c77db0?w=500"))
            
            # Sides
            db.session.add(FoodItem(name="French Fries", category="Sides", ingredients="Potatoes, Salt, Oil", price=4.0, image_url="https://images.unsplash.com/photo-1602923112851-6967c5224f1e?w=500"))
            db.session.add(FoodItem(name="Onion Rings", category="Sides", ingredients="Onions, Batter, Oil", price=5.0, image_url="https://images.unsplash.com/photo-1568901393947-1d09a3097756?w=500"))
            db.session.add(FoodItem(name="Garlic Bread", category="Sides", ingredients="Bread, Garlic, Butter, Parsley", price=4.5, image_url="https://images.unsplash.com/photo-1568901393947-1d09a3097756?w=500"))
            db.session.add(FoodItem(name="Mozzarella Sticks", category="Sides", ingredients="Mozzarella, Breadcrumbs, Marinara Sauce", price=6.0, image_url="https://images.unsplash.com/photo-1568901393947-1d09a3097756?w=500"))
            db.session.add(FoodItem(name="Chicken Wings", category="Sides", ingredients="Chicken Wings, BBQ Sauce, Ranch", price=8.0, image_url="https://images.unsplash.com/photo-1593560708920-61dd98c46a4e?w=500"))
            db.session.add(FoodItem(name="Nachos", category="Sides", ingredients="Tortilla Chips, Cheese, Jalapenos, Sour Cream", price=7.0, image_url="https://images.unsplash.com/photo-1525221411413-272a90c77db0?w=500"))
            
            # Desserts
            db.session.add(FoodItem(name="Chocolate Cake", category="Desserts", ingredients="Flour, Sugar, Cocoa, Eggs, Butter", price=6.0, image_url="https://images.unsplash.com/photo-1578950435899-c4c6f0562d70?w=500"))
            db.session.add(FoodItem(name="Cheesecake", category="Desserts", ingredients="Cream Cheese, Graham Cracker Crust, Fruit Topping", price=5.5, image_url="https://images.unsplash.com/photo-1571115177098-24ec42ed1c0e?w=500"))
            db.session.add(FoodItem(name="Ice Cream Sundae", category="Desserts", ingredients="Vanilla Ice Cream, Chocolate Sauce, Nuts, Whipped Cream", price=4.5, image_url="https://images.unsplash.com/photo-1551024506-0bccd828d307?w=500"))
            db.session.add(FoodItem(name="Apple Pie", category="Desserts", ingredients="Apples, Cinnamon, Pie Crust, Sugar", price=5.0, image_url="https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=500"))
            db.session.add(FoodItem(name="Brownies", category="Desserts", ingredients="Flour, Chocolate, Butter, Sugar, Nuts", price=3.5, image_url="https://images.unsplash.com/photo-1578950435899-c4c6f0562d70?w=500"))
            
            # Drinks
            db.session.add(FoodItem(name="Cola", category="Drinks", ingredients="Carbonated Water, Sugar, Caramel Color", price=2.5, image_url="https://images.unsplash.com/photo-1594736797933-4206393a2a68?w=500"))
            db.session.add(FoodItem(name="Lemonade", category="Drinks", ingredients="Lemon Juice, Water, Sugar", price=3.0, image_url="https://images.unsplash.com/photo-1514565131-fce0801e5785?w=500"))
            db.session.add(FoodItem(name="Iced Tea", category="Drinks", ingredients="Tea, Sugar, Ice", price=2.5, image_url="https://images.unsplash.com/photo-1594736797933-4206393a2a68?w=500"))
            db.session.add(FoodItem(name="Coffee", category="Drinks", ingredients="Coffee Beans, Water, Milk", price=3.0, image_url="https://images.unsplash.com/photo-1517686469429-8bdb88b9f907?w=500"))
            db.session.add(FoodItem(name="Orange Juice", category="Drinks", ingredients="Orange Juice", price=3.5, image_url="https://images.unsplash.com/photo-1594736797933-4206393a2a68?w=500"))
            
            # Breakfast
            db.session.add(FoodItem(name="Pancakes", category="Breakfast", ingredients="Flour, Eggs, Milk, Syrup, Butter", price=8.0, image_url="https://images.unsplash.com/photo-1506084862013-f4a0277629a0?w=500"))
            db.session.add(FoodItem(name="French Toast", category="Breakfast", ingredients="Bread, Eggs, Milk, Syrup, Butter", price=8.5, image_url="https://images.unsplash.com/photo-1506084862013-0400278f0fac?w=500"))
            db.session.add(FoodItem(name="Omelette", category="Breakfast", ingredients="Eggs, Cheese, Vegetables, Ham", price=9.0, image_url="https://images.unsplash.com/photo-1574484282799-05c2b9beaaef?w=500"))
            db.session.add(FoodItem(name="Avocado Toast", category="Breakfast", ingredients="Bread, Avocado, Salt, Pepper, Lemon", price=9.5, image_url="https://images.unsplash.com/photo-1525221411413-272a90c77db0?w=500"))
            db.session.add(FoodItem(name="Breakfast Burrito", category="Breakfast", ingredients="Tortilla, Eggs, Cheese, Sausage, Potatoes", price=9.0, image_url="https://images.unsplash.com/photo-1585127555578-10e623262399?w=500"))
            
            # Asian
            db.session.add(FoodItem(name="Sushi Roll", category="Asian", ingredients="Rice, Fish, Seaweed, Wasabi", price=12.0, image_url="https://images.unsplash.com/photo-1579888379508-1853a1e27be0?w=500"))
            db.session.add(FoodItem(name="Pad Thai", category="Asian", ingredients="Rice Noodles, Shrimp, Peanuts, Bean Sprouts", price=11.0, image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500"))
            db.session.add(FoodItem(name="Chicken Fried Rice", category="Asian", ingredients="Rice, Chicken, Eggs, Soy Sauce, Vegetables", price=10.0, image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500"))
            db.session.add(FoodItem(name="Beef Teriyaki", category="Asian", ingredients="Beef, Teriyaki Sauce, Rice, Vegetables", price=13.0, image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500"))
            db.session.add(FoodItem(name="Vegetable Curry", category="Asian", ingredients="Vegetables, Curry Sauce, Rice", price=10.5, image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500"))
            
            # Mexican
            db.session.add(FoodItem(name="Tacos", category="Mexican", ingredients="Tortilla, Beef, Lettuce, Cheese, Salsa", price=8.0, image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500"))
            db.session.add(FoodItem(name="Burrito", category="Mexican", ingredients="Tortilla, Rice, Beans, Beef, Cheese, Salsa", price=9.5, image_url="https://images.unsplash.com/photo-1585127555578-10e623262399?w=500"))
            db.session.add(FoodItem(name="Quesadilla", category="Mexican", ingredients="Tortilla, Cheese, Chicken, Salsa", price=8.5, image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500"))
            db.session.add(FoodItem(name="Nachos Supreme", category="Mexican", ingredients="Tortilla Chips, Beef, Cheese, Lettuce, Tomatoes", price=9.0, image_url="https://images.unsplash.com/photo-1525221411413-272a90c77db0?w=500"))
            db.session.add(FoodItem(name="Enchiladas", category="Mexican", ingredients="Tortillas, Chicken, Cheese, Enchilada Sauce", price=10.0, image_url="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500"))
            
            # Healthy Options
            db.session.add(FoodItem(name="Grilled Chicken Salad", category="Healthy", ingredients="Grilled Chicken, Mixed Greens, Veggies, Olive Oil", price=11.5, image_url="https://images.unsplash.com/photo-1546793665-c74683f339c1?w=500"))
            db.session.add(FoodItem(name="Quinoa Bowl", category="Healthy", ingredients="Quinoa, Vegetables, Avocado, Lemon Dressing", price=10.5, image_url="https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=500"))
            db.session.add(FoodItem(name="Smoothie Bowl", category="Healthy", ingredients="Fruit, Yogurt, Granola, Honey", price=8.5, image_url="https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=500"))
            db.session.add(FoodItem(name="Veggie Stir Fry", category="Healthy", ingredients="Mixed Vegetables, Soy Sauce, Rice", price=9.5, image_url="https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=500"))
            db.session.add(FoodItem(name="Salmon Fillet", category="Healthy", ingredients="Salmon, Lemon, Herbs, Vegetables", price=14.0, image_url="https://images.unsplash.com/photo-1504674900247-0877df9cc836?w=500"))
            
            db.session.commit()
    app.run(debug=True)