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

        # Level 4 - the balance change per account id as timestamp, balance 
        # kept outside of self.accounts so that ids can keep their history

        self.balance_history = {}

    def _record_balance(self, timestamp: int, account_id: str, balance: int | None) -> None:
        """
        Adds (timestamp, balance) to the account's history. 
        When the balance is None it means that the account was merged away
        """

        if account_id not in self.balance_history:
            self.balance_history[account_id] = []
            
        self.balance_history[account_id].append((timestamp, balance))

    def _process_cashbacks(self, timestamp: int) -> None:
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

            self._record_balance(due_time, payment["account_id"], self.accounts[payment["account_id"]]["balance"])

    def create_account(self, timestamp: int, account_id: str) -> bool:
        if account_id in self.accounts:
            return False

        self.accounts[account_id] = {
            "account_opened" : timestamp, 
            "balance": 0,
            "total_outgoing":0 
        }

        self._record_balance(timestamp, account_id, 0) 

        return True 

    def deposit(self, timestamp: int, account_id: str, amount: int) -> int | None:
        self._process_cashbacks(timestamp)

        if account_id in self.accounts:
            self.accounts[account_id]["balance"] += amount 
            self._record_balance(timestamp, account_id, self.accounts[account_id]["balance"]) 
            return self.accounts[account_id]["balance"]
        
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

              self._record_balance(timestamp, source_account_id, self.accounts[source_account_id]["balance"])  
              self._record_balance(timestamp, target_account_id, self.accounts[target_account_id]["balance"])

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
        self._record_balance(timestamp, account_id, self.accounts[account_id]["balance"])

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

    def merge_accounts(self, timestamp: int, account_id_1: str, account_id_2: str) -> bool:
        self._process_cashbacks(timestamp) 
        """
        Moves account 2's balance, spending, payments into account 1
        It then removes account 2 after
        """

        if (account_id_1 == account_id_2  
            or account_id_1 not in self.accounts
            or account_id_2 not in self.accounts): 
            return False

        self.accounts[account_id_1]["balance"] += self.accounts[account_id_2]["balance"] 
        self.accounts[account_id_1]["total_outgoing"] += self.accounts[account_id_2]["total_outgoing"]

        # with payments now in account 1 the cashback and status checks go to it now
        for payment_id in self.payments: 
            if self.payments[payment_id]["account_id"] == account_id_2: 
                self.payments[payment_id]["account_id"] = account_id_1

        del self.accounts[account_id_2]

        # Marks account 2 as None so that it stops existing at the given time
        self._record_balance(timestamp, account_id_1, self.accounts[account_id_1]["balance"])
        self._record_balance(timestamp, account_id_2, None) 

        return True

    def get_balance(self, timestamp: int, account_id: str, time_at: int) -> int | None:
        self._process_cashbacks(timestamp) 

        # Runs through the history in order and keeps the last balance
        # at or before time_at and it will stay None if the account didnt' exist or merged away
        balance_at_time = None
        for entry_time, balance in self.balance_history.get(account_id, []): 
            if entry_time > time_at: 
                break
            balance_at_time = balance

        return balance_at_time

    
