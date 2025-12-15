# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import boto3
import time
import threading
import os
import webbrowser
import random
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import requests
import json

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:   
    HAS_PIL = False

# ==================== HE THONG ACTIVE KEY ONLINE ====================
class OnlineKeyValidator:
    API_URL = "https://raw.githubusercontent.com/tranhoanganh2002/aws-proxy-keys/refs/heads/main/allowed_keys.json"
    CACHE_FILE = ". key_cache. dat"
    CACHE_TIMEOUT = 300
    
    def __init__(self):
        self.last_check = 0
        self.cached_keys = []
    
    @staticmethod
    def hash_key(access_key):
        return hashlib.sha256(access_key.encode()).hexdigest()
    
    def get_allowed_keys(self):
        current_time = time.time()
        if current_time - self. last_check < self.CACHE_TIMEOUT and self.cached_keys:
            return self.cached_keys
        try:
            response = requests.get(self.API_URL, timeout=10)
            if response.status_code == 200:
                data = response.json()
                self.cached_keys = data.get('allowed_keys', [])
                self.last_check = current_time
                self._save_cache()
                return self.cached_keys
            else:
                return self._load_cache()
        except:
            return self._load_cache()
    
    def _save_cache(self):
        try:
            data = json.dumps({'keys': self.cached_keys, 'time': self.last_check})
            encoded = base64.b64encode(data.encode()).decode()
            with open(self.CACHE_FILE, 'w', encoding='utf-8') as f:
                f.write(encoded)
        except:  
            pass
    
    def _load_cache(self):
        try:
            if os.path.exists(self. CACHE_FILE):
                with open(self.CACHE_FILE, 'r', encoding='utf-8') as f:
                    encoded = f.read()
                    data = json.loads(base64.b64decode(encoded).decode())
                    self.cached_keys = data.get('keys', [])
                    self. last_check = data.get('time', 0)
                    return self.cached_keys
        except:
            pass
        return []
    
    def is_valid(self, access_key):
        if not access_key or len(access_key) < 16:
            return False
        key_hash = self.hash_key(access_key)
        allowed_keys = self.get_allowed_keys()
        return key_hash in allowed_keys
    
    def check_aws_credentials(self, access_key, secret_key):
        try:
            sts = boto3.client('sts', aws_access_key_id=access_key, aws_secret_access_key=secret_key)
            sts.get_caller_identity()
            return True
        except:  
            return False

# ==================== BO DEM SU DUNG ====================
class UsageCounter:
    COUNTER_FILE = ".usage_counter. json"
    
    def __init__(self):
        self.counters = self._load_counters()
    
    def _load_counters(self):
        try:
            if os. path.exists(self.COUNTER_FILE):
                with open(self.COUNTER_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except:
            pass
        return {}
    
    def _save_counters(self):
        try:
            with open(self.COUNTER_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.counters, f, indent=2)
        except:
            pass
    
    def get_stats(self, access_key):
        key_hash = hashlib.sha256(access_key.encode()).hexdigest()[:16]
        return self.counters.get(key_hash, {'ip_changes': 0, 'vps_deletions': 0})
    
    def increment_ip(self, access_key, count=1):
        key_hash = hashlib.sha256(access_key.encode()).hexdigest()[:16]
        if key_hash not in self.counters:
            self.counters[key_hash] = {'ip_changes': 0, 'vps_deletions': 0}
        self.counters[key_hash]['ip_changes'] += count
        self._save_counters()
    
    def increment_delete(self, access_key, count=1):
        key_hash = hashlib.sha256(access_key.encode()).hexdigest()[:16]
        if key_hash not in self.counters:
            self.counters[key_hash] = {'ip_changes': 0, 'vps_deletions': 0}
        self.counters[key_hash]['vps_deletions'] += count
        self._save_counters()

# ==================== DONG BO LEN GITHUB ====================
class UsageReporter:
    GITHUB_TOKEN = ""  # DE TRONG - Khong can token trong tool khach
    GITHUB_USERNAME = "tranhoanganh2002"
    REPO_NAME = "aws-proxy-keys"
    STATS_FILE = "usage_stats.json"
    
    @staticmethod
    def report_usage(access_key, ip_changes, vps_deletions):
        if not UsageReporter.GITHUB_TOKEN: 
            return False
            
        try:
            key_hash = hashlib.sha256(access_key.encode()).hexdigest()[:16]
            
            url = f"https://api.github.com/repos/{UsageReporter.GITHUB_USERNAME}/{UsageReporter.REPO_NAME}/contents/{UsageReporter.STATS_FILE}"
            headers = {
                'Authorization': f'token {UsageReporter.GITHUB_TOKEN}',
                'Accept': 'application/vnd.github.v3+json'
            }
            
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                sha = response.json().get('sha', '')
                content = base64.b64decode(response. json()['content']).decode()
                stats = json.loads(content)
            else:
                sha = ''
                stats = {}
            
            stats[key_hash] = {
                'ip_changes': ip_changes,
                'vps_deletions': vps_deletions,
                'last_update': time.strftime('%Y-%m-%d %H:%M:%S'),
                'key_prefix': access_key[: 8] + '...'
            }
            
            data_upload = {
                'message': f'Update usage:  {ip_changes} IPs, {vps_deletions} deletions',
                'content': base64.b64encode(json. dumps(stats, indent=2).encode()).decode(),
                'branch': 'main'
            }
            
            if sha:
                data_upload['sha'] = sha
            
            requests.put(url, headers=headers, json=data_upload, timeout=10)
            return True
        except:
            return False

# ==================== TOOL CHINH ====================
class AWSProxyGenerator:
    def __init__(self, root):
        self.root = root
        self.root.title("TrnHA - AWS Proxy Tool")
        self.root.geometry("750x850")
        self.root.resizable(False, False)
        self.root.configure(bg='#0d1117')
        
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TNotebook', background='#0d1117', borderwidth=0)
        style.configure('TNotebook.Tab', 
                       background='#161b22', 
                       foreground='#58a6ff', 
                       padding=[20, 10], 
                       font=('Segoe UI', 10, 'bold'))
        style.map('TNotebook.Tab', 
                 background=[('selected', '#1f6feb')], 
                 foreground=[('selected', '#ffffff')])
        
        self. ami_cache = {}
        self.proxy_tag = "AnhEmToolProxy"
        self.instance_checkboxes = {}
        self.show_all_vps = tk.BooleanVar(value=True)
        self.proxy_results = []
        self.access_key_validated = False
        self.key_validator = OnlineKeyValidator()
        self.usage_counter = UsageCounter()
        
        self.create_widgets()
    
    def validate_access_key(self, access_key, secret_key):
        if self.access_key_validated:
            return True
        
        if not self.key_validator.is_valid(access_key):
            messagebox.showerror("ACCESS KEY CHUA KICH HOAT", 
                "Access Key nay chua duoc kich hoat!\n\n" +
                "Vui long lien he admin de active:\n\n" +
                "ADMIN:  Tran Hoang Anh\n" +
                "Zalo: 0984790581\n\n" +
                "Gui Access Key cua ban de duoc active!")
            return False
        
        if not self.key_validator.check_aws_credentials(access_key, secret_key):
            messagebox.showerror("SAI THONG TIN AWS", 
                "Access Key hoac Secret Key khong dung!\n\n" +
                "Vui long kiem tra lai thong tin.")
            return False
        
        self.access_key_validated = True
        messagebox.showinfo("XAC THUC THANH CONG", 
            "Access Key da duoc kich hoat!\n\n" +
            "Ban co the su dung tool.")
        return True
    
    # Các hàm khác sẽ tiếp tục... 

if __name__ == "__main__": 
    try:
        root = tk. Tk()
        app = AWSProxyGenerator(root)
        root.mainloop()
    except Exception as e:
        print(f"LOI: {e}")
        import traceback
        traceback. print_exc()
