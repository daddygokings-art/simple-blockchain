import hashlib
import json
import time
from typing import List, Optional, Any


class Block:
    def __init__(self, index: int, transactions: List[dict], timestamp: float, previous_hash: str, nonce: int = 0):
        self.index = index
        self.transactions = transactions
        self.timestamp = timestamp
        self.previous_hash = previous_hash
        self.nonce = nonce
        self.hash = self.compute_hash()

    def compute_hash(self) -> str:
        block_string = json.dumps({
            "index": self.index,
            "transactions": self.transactions,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
        }, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()

    def __repr__(self) -> str:
        return f"Block({self.index}, hash={self.hash[:8]}..., prev={self.previous_hash[:8]}...)"


class Blockchain:
    DIFFICULTY = 4

    def __init__(self):
        self.chain: List[Block] = []
        self.pending_transactions: List[dict] = []
        self.create_genesis_block()

    def create_genesis_block(self):
        genesis = Block(0, ["Genesis Block"], time.time(), "0" * 64)
        genesis.hash = genesis.compute_hash()
        self.chain.append(genesis)

    @property
    def last_block(self) -> Block:
        return self.chain[-1]

    def add_transaction(self, sender: str, recipient: str, amount: float) -> int:
        self.pending_transactions.append({
            "sender": sender,
            "recipient": recipient,
            "amount": amount,
        })
        return self.last_block.index + 1

    def proof_of_work(self, block: Block) -> str:
        block.nonce = 0
        computed_hash = block.compute_hash()
        while not computed_hash.startswith("0" * self.DIFFICULTY):
            block.nonce += 1
            computed_hash = block.compute_hash()
        return computed_hash

    def add_block(self, block: Block, proof: str) -> bool:
        previous_hash = self.last_block.hash
        if previous_hash != block.previous_hash:
            return False
        if not proof.startswith("0" * self.DIFFICULTY):
            return False
        if proof != block.compute_hash():
            return False
        block.hash = proof
        self.chain.append(block)
        return True

    def mine_block(self) -> Optional[Block]:
        if not self.pending_transactions:
            return None
        block = Block(
            index=self.last_block.index + 1,
            transactions=self.pending_transactions[:],
            timestamp=time.time(),
            previous_hash=self.last_block.hash,
        )
        proof = self.proof_of_work(block)
        self.add_block(block, proof)
        self.pending_transactions = []
        return block

    def is_chain_valid(self) -> bool:
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]
            if current.hash != current.compute_hash():
                return False
            if current.previous_hash != previous.hash:
                return False
            if not current.hash.startswith("0" * self.DIFFICULTY):
                return False
        return True

    def to_dict(self) -> list:
        return [{
            "index": b.index,
            "transactions": b.transactions,
            "timestamp": b.timestamp,
            "previous_hash": b.previous_hash,
            "nonce": b.nonce,
            "hash": b.hash,
        } for b in self.chain]


class BlockchainAPI:
    def __init__(self, host: str = "127.0.0.1", port: int = 5000):
        self.blockchain = Blockchain()
        self.host = host
        self.port = port

    def run_server(self):
        try:
            from flask import Flask, jsonify, request

            app = Flask(__name__)

            @app.route("/chain", methods=["GET"])
            def get_chain():
                return jsonify(self.blockchain.to_dict()), 200

            @app.route("/transactions/new", methods=["POST"])
            def new_transaction():
                data = request.get_json()
                if not data or not all(k in data for k in ("sender", "recipient", "amount")):
                    return jsonify({"error": "Missing fields"}), 400
                idx = self.blockchain.add_transaction(data["sender"], data["recipient"], data["amount"])
                return jsonify({"message": f"Transaction will be added to block {idx}"}), 201

            @app.route("/mine", methods=["GET"])
            def mine():
                block = self.blockchain.mine_block()
                if block is None:
                    return jsonify({"error": "No transactions to mine"}), 400
                return jsonify({
                    "message": "New block mined",
                    "block": {
                        "index": block.index,
                        "transactions": block.transactions,
                        "hash": block.hash,
                        "previous_hash": block.previous_hash,
                    }
                }), 200

            @app.route("/validate", methods=["GET"])
            def validate():
                valid = self.blockchain.is_chain_valid()
                return jsonify({"valid": valid}), 200

            print(f"Blockchain node running on http://{self.host}:{self.port}")
            app.run(host=self.host, port=self.port)

        except ImportError:
            print("Flask not installed. Run in CLI mode with:")
            print("  python blockchain.py cli")


def cli_mode():
    bc = Blockchain()
    print("Simple Blockchain CLI")
    print("Commands: add <sender> <recipient> <amount> | mine | chain | validate | quit")
    while True:
        try:
            cmd = input("> ").strip().split()
            if not cmd:
                continue
            if cmd[0] == "quit":
                break
            elif cmd[0] == "add" and len(cmd) == 4:
                idx = bc.add_transaction(cmd[1], cmd[2], float(cmd[3]))
                print(f"Transaction added to block {idx}")
            elif cmd[0] == "mine":
                block = bc.mine_block()
                if block:
                    print(f"Mined: {block}")
                else:
                    print("No pending transactions")
            elif cmd[0] == "chain":
                for b in bc.chain:
                    print(f"  [{b.index}] {b.hash[:16]}... | txs={len(b.transactions)}")
            elif cmd[0] == "validate":
                print(f"Chain valid: {bc.is_chain_valid()}")
            else:
                print("Unknown command")
        except (EOFError, KeyboardInterrupt):
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "cli":
        cli_mode()
    elif len(sys.argv) > 1 and sys.argv[1] == "server":
        api = BlockchainAPI()
        api.run_server()
    else:
        cli_mode()
