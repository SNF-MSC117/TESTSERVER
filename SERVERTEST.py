import socket
import threading
import json
import time
import random
import math
HOST = "0.0.0.0"
PORT = 5555

TICK_RATE = 20
DT = 1.0 / TICK_RATE

MAP_SIZE = 2000

MAX_PLAYERS_PER_RAID = 6
BOT_COUNT = 3

clients = {}
raids = {}
client_lock = threading.Lock()
def clamp(value, low, high):
    return max(low, min(high, value))


def distance(x1, y1, x2, y2):
    return math.hypot(x2 - x1, y2 - y1)


def create_bot():
    return {
        "id": f"bot_{random.randint(100000,999999)}",
        "x": random.randint(100, MAP_SIZE - 100),
        "y": random.randint(100, MAP_SIZE - 100),
        "hp": 1200,
        "alive": True,
        "armor_level": 5,
        "armor_flesh_red": 0.20,
        "armor_shock_red": 0.15,
        "helmet_level": 5,
        "helmet_defense": 70,
        "fire_timer": random.uniform(0.3, 1.0),
        "move_timer": random.uniform(0.2, 1.0),
    }


def calculate_penetration(pen_power, armor_level):
    chance = pen_power / (armor_level * 50)
    return max(0.10, min(0.95, chance))


def apply_damage(entity, flesh, shock):
    flesh *= (1 - entity.get("armor_flesh_red", 0))
    shock *= (1 - entity.get("armor_shock_red", 0))
    total = flesh * 0.7 + shock * 0.3
    entity["hp"] -= total
    if entity["hp"] <= 0:
        entity["alive"] = False
        entity["hp"] = 0
        class Raid:
    def __init__(self, raid_id):
        self.id = raid_id
        self.players = {}
        self.bots = []
        self.bullets = []
        self.loot = []
        self.last_update = time.time()

        for _ in range(BOT_COUNT):
            self.bots.append(create_bot())

    def add_player(self, player_id):
        spawn_x = random.randint(200, MAP_SIZE - 200)
        spawn_y = random.randint(200, MAP_SIZE - 200)

        self.players[player_id] = {
            "id": player_id,
            "x": spawn_x,
            "y": spawn_y,
            "hp": 100,
            "alive": True,
            "downed": False,
            "armor_level": 3,
            "armor_flesh_red": 0.10,
            "armor_shock_red": 0.10,
            "helmet_level": 3,
            "helmet_defense": 50,
            "angle": 0.0,
        }

    def remove_player(self, player_id):
        if player_id in self.players:
            del self.players[player_id]

    def add_bullet(self, x, y, angle, owner):
        self.bullets.append({
            "x": x,
            "y": y,
            "prev_x": x,
            "prev_y": y,
            "angle": angle,
            "speed": 900,
            "pen_power": 150,
            "flesh": 80,
            "shock": 60,
            "owner": owner,
            "alive": True,
        })

    def add_loot_drop(self, x, y, source_type):
        self.loot.append({
            "id": f"loot_{random.randint(100000,999999)}",
            "x": x,
            "y": y,
            "items": [
                {"name": "Ammo", "rarity": "grey"},
                {"name": "Medkit", "rarity": "blue"},
                {"name": "Valuable", "rarity": random.choice(["purple", "gold", "red"])},
            ],
            "source_type": source_type,
        })

    def update_players(self):
        for player in self.players.values():
            if player["hp"] < 50 and player["alive"]:
                player["downed"] = True
            else:
                player["downed"] = False

    def update_bots(self, dt):
        player_list = [p for p in self.players.values() if p["alive"]]
        if not player_list:
            return

        for bot in self.bots:
            if not bot["alive"]:
                continue

            nearest = None
            nearest_dist = 999999

            for p in player_list:
                d = distance(bot["x"], bot["y"], p["x"], p["y"])
                if d < nearest_dist:
                    nearest_dist = d
                    nearest = p

            if nearest is None:
                continue

            dx = nearest["x"] - bot["x"]
            dy = nearest["y"] - bot["y"]
            d = math.hypot(dx, dy)

            if d > 0:
                dx /= d
                dy /= d

            if nearest_dist > 120:
                bot["x"] += dx * 80 * dt
                bot["y"] += dy * 80 * dt

            bot["x"] = clamp(bot["x"], 0, MAP_SIZE)
            bot["y"] = clamp(bot["y"], 0, MAP_SIZE)

            bot["fire_timer"] -= dt
            if nearest_dist < 250 and bot["fire_timer"] <= 0:
                base_angle = math.atan2(nearest["y"] - bot["y"], nearest["x"] - bot["x"])
                spread = math.radians(random.uniform(-3, 3))
                self.add_bullet(bot["x"], bot["y"], base_angle + spread, bot["id"])
                bot["fire_timer"] = random.uniform(0.6, 1.2)

    def update_bullets(self, dt):
        for bullet in self.bullets:
            if not bullet["alive"]:
                continue

            bullet["prev_x"] = bullet["x"]
            bullet["prev_y"] = bullet["y"]

            bullet["x"] += math.cos(bullet["angle"]) * bullet["speed"] * dt
            bullet["y"] += math.sin(bullet["angle"]) * bullet["speed"] * dt

            if bullet["x"] < 0 or bullet["x"] > MAP_SIZE or bullet["y"] < 0 or bullet["y"] > MAP_SIZE:
                bullet["alive"] = False
                continue

            # Hit players
            for pid, player in self.players.items():
                if not player["alive"]:
                    continue
                if bullet["owner"] == pid:
                    continue

                if distance(bullet["x"], bullet["y"], player["x"], player["y"]) < 15:
                    chance = calculate_penetration(bullet["pen_power"], player["armor_level"])
                    if random.random() < chance:
                        apply_damage(player, bullet["flesh"], bullet["shock"])
                        if not player["alive"]:
                            self.add_loot_drop(player["x"], player["y"], "player")
                    bullet["alive"] = False
                    break

            if not bullet["alive"]:
                continue

            # Hit bots
            for bot in self.bots:
                if not bot["alive"]:
                    continue
                if bullet["owner"] == bot["id"]:
                    continue

                if distance(bullet["x"], bullet["y"], bot["x"], bot["y"]) < 15:
                    chance = calculate_penetration(bullet["pen_power"], bot["armor_level"])
                    if random.random() < chance:
                        apply_damage(bot, bullet["flesh"], bullet["shock"])
                        if not bot["alive"]:
                            self.add_loot_drop(bot["x"], bot["y"], "bot")
                    bullet["alive"] = False
                    break

        self.bullets = [b for b in self.bullets if b["alive"]]

    def update(self):
        now = time.time()
        dt = now - self.last_update
        self.last_update = now

        self.update_players()
        self.update_bots(dt)
        self.update_bullets(dt)

    def get_state(self):
        return {
            "players": self.players,
            "bots": self.bots,
            "bullets": self.bullets,
            "loot": self.loot,
        }
    def handle_client(conn, addr):
    raid = get_or_create_raid()
    player_id = str(id(conn))

    with client_lock:
        clients[player_id] = conn

    raid.add_player(player_id)

    try:
        while True:
            data = conn.recv(4096).decode()
            if not data:
                break

            packet = json.loads(data)

            if packet.get("type") == "move":
                if player_id in raid.players:
                    raid.players[player_id]["x"] = clamp(packet.get("x", raid.players[player_id]["x"]), 0, MAP_SIZE)
                    raid.players[player_id]["y"] = clamp(packet.get("y", raid.players[player_id]["y"]), 0, MAP_SIZE)
                    raid.players[player_id]["angle"] = packet.get("angle", raid.players[player_id]["angle"])

            elif packet.get("type") == "shoot":
                raid.add_bullet(
                    packet.get("x", raid.players[player_id]["x"]),
                    packet.get("y", raid.players[player_id]["y"]),
                    packet.get("angle", 0),
                    player_id
                )

            elif packet.get("type") == "pickup":
                loot_id = packet.get("loot_id")
                for loot in raid.loot:
                    if loot["id"] == loot_id and loot["items"]:
                        loot["items"].pop()
                        break

            state = raid.get_state()
            conn.sendall(json.dumps(state).encode())

    except Exception:
        pass

    finally:
        raid.remove_player(player_id)

        with client_lock:
            if player_id in clients:
                del clients[player_id]

        conn.close()
        def server_update_loop():
    while True:
        for raid in raids.values():
            raid.update()
        time.sleep(DT)
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind((HOST, PORT))
server.listen()

print(f"SERVER RUNNING ON {HOST}:{PORT}")

threading.Thread(target=server_update_loop, daemon=True).start()

while True:
    conn, addr = server.accept()
    print("CONNECTED:", addr)
    threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
