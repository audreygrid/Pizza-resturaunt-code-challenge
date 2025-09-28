#!/usr/bin/env python3
import os
from flask import Flask, request, jsonify
from flask_migrate import Migrate
from flask_restful import Api, Resource

from models import db, Restaurant, RestaurantPizza, Pizza

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.environ.get("DB_URI", f"sqlite:///{os.path.join(BASE_DIR, 'app.db')}")

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.json.compact = False

# initialize db and migrations
db.init_app(app)
migrate = Migrate(app, db)

api = Api(app)


@app.route("/")
def index():
    return "<h1>Code challenge</h1>"


# ---- Resources ----

class Restaurants(Resource):
    def get(self):
        restaurants = Restaurant.query.all()
        # return only id, name, address per spec
        result = [{"id": r.id, "name": r.name, "address": r.address} for r in restaurants]
        return result, 200


class RestaurantById(Resource):
    def get(self, id):
        restaurant = Restaurant.query.get(id)
        if not restaurant:
            return {"error": "Restaurant not found"}, 404

        # Build the restaurant dict including restaurant_pizzas as required
        restaurant_data = {
            "id": restaurant.id,
            "name": restaurant.name,
            "address": restaurant.address,
            "restaurant_pizzas": []
        }

        for rp in restaurant.restaurant_pizzas:
            rp_data = {
                "id": rp.id,
                "pizza_id": rp.pizza_id,
                "restaurant_id": rp.restaurant_id,
                "price": rp.price,
                # nested pizza object as spec wants
                "pizza": {
                    "id": rp.pizza.id,
                    "name": rp.pizza.name,
                    "ingredients": rp.pizza.ingredients
                }
            }
            restaurant_data["restaurant_pizzas"].append(rp_data)

        return restaurant_data, 200

    def delete(self, id):
        restaurant = Restaurant.query.get(id)
        if not restaurant:
            return {"error": "Restaurant not found"}, 404

        # because cascade is configured, deleting restaurant will delete related restaurant_pizzas
        db.session.delete(restaurant)
        db.session.commit()
        # empty response body and appropriate status
        return "", 204


class Pizzas(Resource):
    def get(self):
        pizzas = Pizza.query.all()
        result = [{"id": p.id, "name": p.name, "ingredients": p.ingredients} for p in pizzas]
        return result, 200


class RestaurantPizzas(Resource):
    def post(self):
        data = request.get_json() or {}
        # required fields: price, pizza_id, restaurant_id
        required = ("price", "pizza_id", "restaurant_id")
        missing = [f for f in required if f not in data]
        if missing:
            return {"errors": [f"Missing required field(s): {', '.join(missing)}"]}, 400

        # ensure referenced pizza and restaurant exist
        pizza = Pizza.query.get(data["pizza_id"])
        restaurant = Restaurant.query.get(data["restaurant_id"])
        errors = []
        if not pizza:
            errors.append("Pizza must exist")
        if not restaurant:
            errors.append("Restaurant must exist")
        if errors:
            return {"errors": errors}, 404

        try:
            new_rp = RestaurantPizza(
                price=data["price"],
                pizza_id=data["pizza_id"],
                restaurant_id=data["restaurant_id"],
            )
            db.session.add(new_rp)
            db.session.commit()

            # build response per spec: include nested pizza and restaurant
            response = {
                "id": new_rp.id,
                "price": new_rp.price,
                "pizza_id": new_rp.pizza_id,
                "restaurant_id": new_rp.restaurant_id,
                "pizza": {
                    "id": new_rp.pizza.id,
                    "name": new_rp.pizza.name,
                    "ingredients": new_rp.pizza.ingredients
                },
                "restaurant": {
                    "id": new_rp.restaurant.id,
                    "name": new_rp.restaurant.name,
                    "address": new_rp.restaurant.address
                }
            }
            return response, 201

        except ValueError as ve:
            # validation thrown by @validates on price
            db.session.rollback()
            return {"errors": ["validation errors"]}, 400
        except Exception as e:
            db.session.rollback()
            # Generic error fallback (could be DB constraint failure, etc.)
            return {"errors": [str(e)]}, 400


# Register resources
api.add_resource(Restaurants, "/restaurants")
api.add_resource(RestaurantById, "/restaurants/<int:id>")
api.add_resource(Pizzas, "/pizzas")
api.add_resource(RestaurantPizzas, "/restaurant_pizzas")


if __name__ == "__main__":
    app.run(port=5555, debug=True)