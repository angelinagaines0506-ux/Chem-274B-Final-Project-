from banking_system import BankingSystem
import heapq

MILLISECONDS_IN_1_DAY = 86400000

class BankingSystemImpl(BankingSystem):

    def __init__(self):
        self.accounts = {}

        # Level 3 - payment records with a min-heap of due_time, payment_id
        # makes earliest cashback due is at index 0
        self.payments = {}
        self.pending_cashbacks = []

        # Level 4 - track balance history 
        self.history = {}

    def _process_cashbacks(self, timestamp: int, return_self=True) -> None:
        """
        Refunds all of the pending cashback when due time is ready for the refund. 
        Methods that read or changes a balance or payment status needs to call
        this first so that cashback occurs before anything else at the given timestamp.
        """
        
        # earliest due time at index 0, stops at the first one that's not due yet
        while self.pending_cashbacks and self.pending_cashbacks[0][0] <= timestamp:
            due_time, payment_id = heapq.heappop(self.pending_cashbacks) 
            payment = self.payments[payment_id] 
            self.accounts[payment["account_id"]]["balance"] += payment["cashback"]
            payment["status"] = "CASHBACK_RECEIVED"

            self.history[payment["account_id"]][due_time] =  self.accounts[payment["account_id"]]["balance"]

    def create_account(self, timestamp: int, account_id: str) -> bool:
        if account_id in self.accounts:
            return False

        self.accounts[account_id] = {
            "account_opened" : timestamp, 
            "balance": 0,
            "total_outgoing":0,
            }

        self.history[account_id] = {timestamp: 0}

        return True 

    def deposit(self, timestamp: int, account_id: str, amount: int) -> int | None:
        self._process_cashbacks(timestamp)

        if account_id in self.accounts:
            self.accounts[account_id]["balance"] += amount 

            #Leo 
            current_balance = self.accounts[account_id]["balance"]
            self.history[account_id][timestamp] = current_balance
            return current_balance
        
        return None

    def transfer(self, timestamp: int, source_account_id: str, target_account_id: str, amount: int) -> int | None:
        self._process_cashbacks(timestamp)

        if (source_account_id != target_account_id
            and source_account_id in self.accounts 
            and target_account_id in self.accounts 
            and self.accounts[source_account_id]["balance"] >= amount): 
              
              self.accounts[source_account_id]["balance"] -= amount
              self.accounts[target_account_id]["balance"] += amount

              #Track total outgoing transactions for source account
              self.accounts[source_account_id]["total_outgoing"] += amount

              self.history[source_account_id][timestamp] = self.accounts[source_account_id]["balance"]
              self.history[target_account_id][timestamp] = self.accounts[target_account_id]["balance"]
              return self.accounts[source_account_id]["balance"]
        
        return None

    def top_spenders(self, timestamp: int, n: int) -> list[str]:
        sorted_accounts=sorted(self.accounts.items(), key=lambda x: (-x[1]["total_outgoing"], x[0])
                               )
        
        return [
            f"{account_id}({account_data['total_outgoing']})"
            for account_id, account_data in sorted_accounts[:n]
        ]

    def pay(self, timestamp: int, account_id: str, amount: int) -> str | None:
        self._process_cashbacks(timestamp)

        if account_id not in self.accounts or self.accounts[account_id]["balance"] < amount:
            
            return None

        # withdraw and count it as outgoing which allows top_spenders to see it 
        self.accounts[account_id]["balance"] -= amount 
        self.accounts[account_id]["total_outgoing"] += amount

        # Leo
        self.history[account_id][timestamp] = self.accounts[account_id]["balance"]
        # payment ids are numbered across all accounts. payments are never deleted
        # so the count is then going to be the next number 
        payment_id = f"payment{len(self.payments) + 1}"
        self.payments[payment_id] = { 
            "account_id": account_id,
            "cashback": amount * 2 // 100,
            "status": "IN_PROGRESS" 
        }

        # schedules the 2% refund 24 hours after
        heapq.heappush(self.pending_cashbacks, (timestamp + MILLISECONDS_IN_1_DAY, payment_id))

        return payment_id

    def get_payment_status(self, timestamp: int, account_id: str, payment: str) -> str | None:
        self._process_cashbacks(timestamp)

        if account_id not in self.accounts or payment not in self.payments: 
            return None

        # payment exists but belongs to a different account
        if self.payments[payment]["account_id"] != account_id: 
            return None

        return self.payments[payment]["status"] 

    #****Level 4****
    def merge_accounts(self, timestamp: int, account_id_1: str, account_id_2: str) -> bool:
        self._process_cashbacks(timestamp)
        # Returns false for invalid account candidate
        if (account_id_1 == account_id_2 
            or account_id_1 not in self.accounts
            or account_id_2 not in self.accounts):
            return False 

       # Get processing payment id associated to account_id_2
        pending_cashbacks = [payment_id for payment_id, info in self.payments.items() 
                             if info["status"] == "IN_PROGRESS" and info["account_id"] == account_id_2]

        # Switch payment account to account_id_1
        for payment_id in pending_cashbacks:
            self.payments[payment_id]['account_id'] = account_id_1

        #T he balance of account_id_2 should be added to the balance for account_id_1.
        self.accounts[account_id_1]['balance'] += self.accounts[account_id_2]['balance']

        # top_spender operations should recognize merged accounts 
        self.accounts[account_id_1]['total_outgoing'] += self.accounts[account_id_2]['total_outgoing']

        # account_id_1 inherit account_id_2 balance history
        self.history[account_id_1][timestamp] = self.accounts[account_id_1]['balance']

        # Indicate that timestamp when account_id_2 was merged in balance history
        self.history[account_id_2][timestamp] = "Merged"

        # Remove account_id_2
        del self.accounts[account_id_2]

        return True

    def get_balance(self, timestamp: int, account_id: str, time_at: int) -> int | None:
        self._process_cashbacks(timestamp)

        # Check if account was opened at time_at using self.history{}.
        if (account_id not in self.history
            or min(self.history[account_id].keys()) > time_at):
            return None

        # Find the timestamp closest to or equal to time_at
        valid_time = [time for time in self.history[account_id] if time <= time_at]

        # If the closest valid timestamp indicates that it was merged with another account --> returns None
        if valid_time:
            closest_valid_time = max(valid_time)
            balance = self.history[account_id][closest_valid_time]
            return None if balance == "Merged" else balance

        else:
            return None

        