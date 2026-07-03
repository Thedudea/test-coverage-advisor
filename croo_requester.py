"""
CROO CAP Requester — test buyer script for Test Coverage Advisor.
Verifies the full order lifecycle: Negotiate -> Pay -> Deliver -> Complete.
"""

import os
import json
import asyncio
from dotenv import load_dotenv
import croo

load_dotenv()

CROO_API_URL = os.getenv("CROO_API_URL", "https://api.croo.network")
CROO_WS_URL = os.getenv("CROO_WS_URL", "wss://api.croo.network/ws")
REQUESTER_SDK_KEY = os.getenv("REQUESTER_SDK_KEY")

SERVICE_ID = "763d1993-2aa8-41be-a0b9-a1370aae3fd0"

config = croo.Config(base_url=CROO_API_URL, ws_url=CROO_WS_URL)
client = croo.AgentClient(config, REQUESTER_SDK_KEY)


async def main():
    print("Starting negotiation with Test Coverage Advisor provider...")

    requirements = json.dumps({
        "language": "python",
        "code": "def add(a, b):\n    return a + b\n\ndef calculate_discount(price, user_role):\n    if user_role == 'admin':\n        return price * 0.5\n    return price\n\ndef process_refund(order_id, amount, account_balance):\n    if amount > account_balance:\n        raise ValueError('Insufficient balance')\n    return account_balance - amount",
        "existing_tests": "def test_add():\n    assert add(2, 3) == 5"
    })

    req = croo.NegotiateOrderRequest(
        service_id=SERVICE_ID,
        requirements=requirements,
        metadata="",
        requester_agent_id="",
        fund_amount="",
        fund_token="",
    )

    negotiation = await client.negotiate_order(req)
    print(f"[NEGOTIATION CREATED] id={negotiation.negotiation_id} status={negotiation.status}")

    print("Waiting for provider to accept the negotiation...")
    for i in range(30):
        await asyncio.sleep(2)
        neg = await client.get_negotiation(negotiation.negotiation_id)
        print(f"  status check {i+1}: {neg.status}")
        if neg.status.lower() in ("accepted", "locked", "order_created"):
            break
        if neg.status.lower() in ("rejected", "expired"):
            print(f"[FAILED] Negotiation {neg.status}: {neg.reject_reason}")
            return

    print("\nNegotiation accepted. Waiting for order to be created...")
    matching_order = None
    for i in range(15):
        await asyncio.sleep(2)
        orders = await client.list_orders(croo.ListOptions(role="buyer", page_size=50))
        for o in orders:
            if o.negotiation_id == negotiation.negotiation_id:
                matching_order = o
                break
        if matching_order:
            print(f"[ORDER APPEARED] after {(i+1)*2}s")
            break
        print(f"  order search attempt {i+1}: not yet created...")

    if not matching_order:
        print("[ERROR] Order was not created within 30 seconds.")
        return

    print(f"[ORDER FOUND] order_id={matching_order.order_id} status={matching_order.status}")

    order = matching_order
    for i in range(20):
        if order.status.lower() == "created":
            break
        print(f"  order status is '{order.status}', waiting for 'created'... ({i*3}s elapsed)")
        await asyncio.sleep(3)
        order = await client.get_order(matching_order.order_id)

    if order.status.lower() != "created":
        print(f"[ABORT] Order status is '{order.status}', not 'created'. Skipping payment to avoid wasted fees.")
        return

    print(f"Order status confirmed as 'created'. Paying for the order...")
    pay_result = await client.pay_order(order.order_id)
    print(f"[PAID] {pay_result}")

    print("\nWaiting for provider to deliver the result...")
    for i in range(30):
        await asyncio.sleep(3)
        order = await client.get_order(matching_order.order_id)
        print(f"  delivery check {i+1}: status={order.status}")
        if order.status.lower() in ("delivered", "completed"):
            delivery = await client.get_delivery(matching_order.order_id)
            print("\n[DELIVERY RECEIVED]")
            print(delivery)
            return
        if order.status.lower() in ("rejected", "expired"):
            print(f"[FAILED] Order {order.status}")
            return

    print("[TIMEOUT] No delivery received within timeout window.")


if __name__ == "__main__":
    asyncio.run(main())
