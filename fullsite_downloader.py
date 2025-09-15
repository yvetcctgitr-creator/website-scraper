from flask import Flask, render_template_string, request, jsonify, send_file
import requests
from bs4 import BeautifulSoup
import os
import re
import urllib.parse
from urllib.parse import urljoin, urlparse
import time
import zipfile
import io
import json
import ipaddress
from collections import defaultdict
from typing import Set, List, Dict, Optional

app = Flask(__name__)

# HTML template for the interface
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Website Downloader</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        h1 {
            color: #333;
            text-align: center;
            margin-bottom: 30px;
        }
        .input-group {
            margin-bottom: 20px;
        }
        label {
            display: block;
            margin-bottom: 5px;
            font-weight: bold;
            color: #555;
        }
        input[type="url"] {
            width: 100%;
            padding: 12px;
            border: 2px solid #ddd;
            border-radius: 5px;
            font-size: 16px;
            box-sizing: border-box;
        }
        input[type="url"]:focus {
            border-color: #4CAF50;
            outline: none;
        }
        .btn {
            background-color: #4CAF50;
            color: white;
            padding: 12px 30px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 16px;
            margin-top: 10px;
        }
        .btn:hover {
            background-color: #45a049;
        }
        .btn:disabled {
            background-color: #cccccc;
            cursor: not-allowed;
        }
        .loading {
            display: none;
            text-align: center;
            margin: 20px 0;
        }
        .spinner {
            border: 4px solid #f3f3f3;
            border-top: 4px solid #3498db;
            border-radius: 50%;
            width: 40px;
            height: 40px;
            animation: spin 2s linear infinite;
            margin: 0 auto;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .result {
            margin-top: 20px;
            padding: 15px;
            border-radius: 5px;
            display: none;
        }
        .success {
            background-color: #d4edda;
            border: 1px solid #c3e6cb;
            color: #155724;
        }
        .error {
            background-color: #f8d7da;
            border: 1px solid #f5c6cb;
            color: #721c24;
        }
        .download-link {
            display: inline-block;
            background-color: #007bff;
            color: white;
            padding: 10px 20px;
            text-decoration: none;
            border-radius: 5px;
            margin-top: 10px;
        }
        .download-link:hover {
            background-color: #0056b3;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🌐 Website İndirici</h1>
        <p style="text-align: center; color: #666; margin-bottom: 30px;">
            Bir web sitesinin tüm dosyalarını indirmek için URL'sini girin
        </p>

        <form id="downloadForm">
            <div class="input-group">
                <label for="url">Website URL:</label>
                <input type="url" id="url" name="url" placeholder="https://example.com" required>
            </div>
            <div class="input-group">
                <label for="depth">Crawl Depth (1-10):</label>
                <input type="number" id="depth" name="depth" value="3" min="1" max="10" style="width: 100px;">
            </div>
            <button type="submit" class="btn" id="downloadBtn">Download Website</button>
        </form>

        <div class="loading" id="loading">
            <div class="spinner"></div>
            <p>Website indiriliyor, lütfen bekleyin...</p>
        </div>

        <div class="result" id="result"></div>
    </div>

    <script>
        document.getElementById('downloadForm').addEventListener('submit', async function(e) {
            e.preventDefault();

            const url = document.getElementById('url').value;
            const depth = document.getElementById('depth').value;
            const loadingDiv = document.getElementById('loading');
            const resultDiv = document.getElementById('result');
            const downloadBtn = document.getElementById('downloadBtn');

            // Show loading, hide result
            loadingDiv.style.display = 'block';
            resultDiv.style.display = 'none';
            downloadBtn.disabled = true;

            try {
                const response = await fetch('/download', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({url: url, depth: parseInt(depth)})
                });

                const data = await response.json();

                if (data.success) {
                    resultDiv.className = 'result success';
                    let keysInfo = '';
                    if (data.keys_found && data.keys_found > 0) {
                        keysInfo = `
                            <p><strong>🔑 Keys/Secrets Found:</strong> ${data.keys_found}</p>
                            <p><strong>Key Types:</strong> ${data.key_types.join(', ')}</p>
                        `;
                    }
                    
                    let languageInfo = '';
                    if (data.languages_detected && Object.keys(data.languages_detected).length > 0) {
                        const languages = Object.entries(data.languages_detected)
                            .map(([lang, count]) => `${lang} (${count})`)
                            .join(', ');
                        languageInfo = `<p><strong>💻 Languages:</strong> ${languages}</p>`;
                    }
                    resultDiv.innerHTML = `
                        <h3>✅ Successfully Downloaded!</h3>
                        <p><strong>Website:</strong> ${data.url}</p>
                        <p><strong>Downloaded files:</strong> ${data.files_count}</p>
                        <p><strong>Crawl depth:</strong> ${data.crawl_depth}</p>
                        <p><strong>Total size:</strong> ${data.total_size}</p>
                        ${languageInfo}
                        ${keysInfo}
                        <a href="/download_zip/${data.zip_file}" class="download-link">📁 Download ZIP File</a>
                    `;
                } else {
                    resultDiv.className = 'result error';
                    resultDiv.innerHTML = `
                        <h3>❌ Hata Oluştu</h3>
                        <p>${data.error}</p>
                    `;
                }
            } catch (error) {
                resultDiv.className = 'result error';
                resultDiv.innerHTML = `
                    <h3>❌ Bağlantı Hatası</h3>
                    <p>Sunucuya bağlanırken bir hata oluştu.</p>
                `;
            }

            // Hide loading, show result
            loadingDiv.style.display = 'none';
            resultDiv.style.display = 'block';
            downloadBtn.disabled = false;
        });
    </script>
</body>
</html>
'''

class WebsiteDownloader:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
        })
        self.downloaded_files = []
        self.base_url = None
        self.visited_urls: Set[str] = set()
        self.found_keys: List[Dict[str, str]] = []
        self.max_depth = 3
        self.current_depth = 0
        self.language_stats: Dict[str, int] = defaultdict(int)
        self.total_size_bytes = 0
        self.max_total_size = 100 * 1024 * 1024  # 100MB total limit
        self.max_files = 500  # Max 500 files
        self.start_time = None

    def validate_url(self, url):
        """Validate URL for SSRF protection - blocks private IPs and only allows http/https"""
        try:
            parsed = urlparse(url)
            
            # Only allow http and https schemes
            if parsed.scheme not in ['http', 'https']:
                raise ValueError(f"Invalid scheme: {parsed.scheme}. Only http and https are allowed.")
            
            hostname = parsed.hostname
            if not hostname:
                raise ValueError("Invalid URL: no hostname found")
            
            # Try to resolve hostname to IP
            try:
                # Check if hostname is already an IP address
                ip = ipaddress.ip_address(hostname)
            except ValueError:
                # Hostname is not an IP, try to resolve it
                import socket
                try:
                    ip = ipaddress.ip_address(socket.gethostbyname(hostname))
                except (socket.gaierror, OSError):
                    raise ValueError(f"Cannot resolve hostname: {hostname}")
            
            # Block private and reserved IP ranges
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast:
                raise ValueError(f"Access to private/reserved IP address {ip} is not allowed")
            
            # Block specific ranges
            blocked_networks = [
                ipaddress.ip_network('10.0.0.0/8'),
                ipaddress.ip_network('172.16.0.0/12'), 
                ipaddress.ip_network('192.168.0.0/16'),
                ipaddress.ip_network('127.0.0.0/8'),
                ipaddress.ip_network('169.254.0.0/16'),  # Link-local
                ipaddress.ip_network('224.0.0.0/4'),    # Multicast
                ipaddress.ip_network('0.0.0.0/8'),      # Current network
            ]
            
            for network in blocked_networks:
                if ip in network:
                    raise ValueError(f"Access to IP address {ip} in blocked network {network} is not allowed")
            
            return True
            
        except Exception as e:
            print(f"URL validation failed for {url}: {str(e)}")
            return False

    def detect_language_and_organize(self, filename, content_type, content):
        """Detect file language/type and return folder organization info"""
        filename_lower = filename.lower()
        content_type_lower = content_type.lower() if content_type else ''
        
        # Initialize default values
        language = 'other'
        folder = 'misc'
        
        # Analyze by file extension first
        _, ext = os.path.splitext(filename_lower)
        
        # Programming languages
        if ext in ['.py', '.pyx', '.pyi']:
            language = 'python'
            folder = 'python'
        elif ext in ['.js', '.jsx', '.mjs']:
            language = 'javascript'
            folder = 'javascript'
        elif ext in ['.ts', '.tsx']:
            language = 'typescript'
            folder = 'typescript'
        elif ext in ['.html', '.htm']:
            language = 'html'
            folder = 'html'
        elif ext in ['.css', '.scss', '.sass', '.less']:
            language = 'css'
            folder = 'css'
        elif ext in ['.php', '.phtml']:
            language = 'php'
            folder = 'php'
        elif ext in ['.java', '.class']:
            language = 'java'
            folder = 'java'
        elif ext in ['.c', '.h']:
            language = 'c'
            folder = 'c'
        elif ext in ['.cpp', '.cxx', '.cc', '.hpp']:
            language = 'cpp'
            folder = 'cpp'
        elif ext in ['.rs']:
            language = 'rust'
            folder = 'rust'
        elif ext in ['.go']:
            language = 'go'
            folder = 'go'
        elif ext in ['.rb']:
            language = 'ruby'
            folder = 'ruby'
        elif ext in ['.cs']:
            language = 'csharp'
            folder = 'csharp'
        elif ext in ['.swift']:
            language = 'swift'
            folder = 'swift'
        elif ext in ['.kt', '.kts']:
            language = 'kotlin'
            folder = 'kotlin'
        elif ext in ['.r', '.rmd']:
            language = 'r'
            folder = 'r'
        elif ext in ['.m', '.mm']:
            language = 'objective-c'
            folder = 'objective-c'
        elif ext in ['.pl', '.pm']:
            language = 'perl'
            folder = 'perl'
        elif ext in ['.sh', '.bash', '.zsh']:
            language = 'shell'
            folder = 'shell'
        elif ext in ['.sql']:
            language = 'sql'
            folder = 'sql'
        elif ext in ['.xml', '.xsl', '.xsd']:
            language = 'xml'
            folder = 'xml'
        elif ext in ['.json']:
            language = 'json'
            folder = 'data'
        elif ext in ['.yml', '.yaml']:
            language = 'yaml'
            folder = 'config'
        elif ext in ['.toml']:
            language = 'toml'
            folder = 'config'
        elif ext in ['.ini', '.cfg', '.conf']:
            language = 'config'
            folder = 'config'
        elif ext in ['.md', '.markdown']:
            language = 'markdown'
            folder = 'docs'
        elif ext in ['.txt', '.log']:
            language = 'text'
            folder = 'docs'
        # Images
        elif ext in ['.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.bmp', '.ico']:
            language = 'image'
            folder = 'images'
        # Fonts
        elif ext in ['.woff', '.woff2', '.ttf', '.otf', '.eot']:
            language = 'font'
            folder = 'fonts'
        # Archives
        elif ext in ['.zip', '.tar', '.gz', '.7z', '.rar']:
            language = 'archive'
            folder = 'archives'
        # Media
        elif ext in ['.mp4', '.avi', '.mov', '.mp3', '.wav', '.ogg']:
            language = 'media'
            folder = 'media'
        
        # If no extension detected, analyze by content type
        if language == 'other' and content_type:
            if 'text/html' in content_type_lower:
                language = 'html'
                folder = 'html'
            elif 'text/css' in content_type_lower:
                language = 'css'
                folder = 'css'
            elif 'javascript' in content_type_lower:
                language = 'javascript'
                folder = 'javascript'
            elif 'application/json' in content_type_lower:
                language = 'json'
                folder = 'data'
            elif 'application/xml' in content_type_lower or 'text/xml' in content_type_lower:
                language = 'xml'
                folder = 'xml'
            elif 'image/' in content_type_lower:
                language = 'image'
                folder = 'images'
            elif 'font/' in content_type_lower or 'application/font' in content_type_lower:
                language = 'font'
                folder = 'fonts'
            elif 'text/plain' in content_type_lower:
                language = 'text'
                folder = 'docs'
        
        # If still no language detected, try to analyze content
        if language == 'other' and content:
            try:
                content_str = content.decode('utf-8', errors='ignore')[:1000]  # First 1000 chars
                content_lower = content_str.lower()
                
                # Look for programming language indicators
                if '<?php' in content_lower or 'function(' in content_lower and '$' in content_lower:
                    language = 'php'
                    folder = 'php'
                elif 'def ' in content_lower and 'import ' in content_lower:
                    language = 'python'
                    folder = 'python'
                elif 'function(' in content_lower and 'var ' in content_lower or 'let ' in content_lower or 'const ' in content_lower:
                    language = 'javascript'
                    folder = 'javascript'
                elif '<html' in content_lower or '<!doctype html' in content_lower:
                    language = 'html'
                    folder = 'html'
                elif 'body {' in content_lower or '.class' in content_lower or '#id' in content_lower:
                    language = 'css'
                    folder = 'css'
                elif '{"' in content_str or '["' in content_str:
                    language = 'json'
                    folder = 'data'
                elif '<?xml' in content_lower or '<root' in content_lower:
                    language = 'xml'
                    folder = 'xml'
            except:
                pass  # Binary content, etc.
        
        return {
            'language': language,
            'folder': folder
        }

    def clean_filename(self, filename):
        """Clean filename to be safe for filesystem"""
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        return filename[:255]  # Limit length

    def get_file_extension(self, url, content_type=None):
        """Get appropriate file extension for a URL"""
        parsed = urlparse(url)
        path = parsed.path

        if path.endswith('/') or not path:
            return '.html'

        _, ext = os.path.splitext(path)
        if ext:
            return ext

        # Guess from content type
        if content_type:
            if 'text/html' in content_type:
                return '.html'
            elif 'text/css' in content_type:
                return '.css'
            elif 'javascript' in content_type:
                return '.js'
            elif 'image' in content_type:
                if 'png' in content_type:
                    return '.png'
                elif 'jpeg' in content_type or 'jpg' in content_type:
                    return '.jpg'
                elif 'gif' in content_type:
                    return '.gif'
                elif 'svg' in content_type:
                    return '.svg'

        return '.html'  # Default

    def extract_keys_from_content(self, content: str, url: str, content_type: str = '') -> List[Dict[str, str]]:
        """Extract potential API keys, secrets, and sensitive data from content"""
        keys = []
        
        # Common key patterns
        key_patterns = {
            'api_key': [
                r'(?i)api[_-]?key["\s]*[=:]["\s]*([a-zA-Z0-9_\-]{16,})',
                r'(?i)apikey["\s]*[=:]["\s]*([a-zA-Z0-9_\-]{16,})',
            ],
            'secret_key': [
                r'(?i)secret[_-]?key["\s]*[=:]["\s]*([a-zA-Z0-9_\-]{16,})',
                r'(?i)private[_-]?key["\s]*[=:]["\s]*([a-zA-Z0-9_\-]{16,})',
            ],
            'token': [
                r'(?i)token["\s]*[=:]["\s]*([a-zA-Z0-9_\-\.]{20,})',
                r'(?i)access[_-]?token["\s]*[=:]["\s]*([a-zA-Z0-9_\-\.]{20,})',
                r'(?i)bearer["\s]*[=:]["\s]*([a-zA-Z0-9_\-\.]{20,})',
            ],
            'password': [
                r'(?i)password["\s]*[=:]["\s]*["\']([^"\']{6,})["\']',
                r'(?i)passwd["\s]*[=:]["\s]*["\']([^"\']{6,})["\']',
            ],
            'database_url': [
                r'(?i)(?:database[_-]?url|db[_-]?url)["\s]*[=:]["\s]*["\']([^"\']+://[^"\']+)["\']',
                r'(?i)connection[_-]?string["\s]*[=:]["\s]*["\']([^"\']+://[^"\']+)["\']',
            ],
            'aws_key': [
                r'AKIA[0-9A-Z]{16}',
                r'(?i)aws[_-]?access[_-]?key[_-]?id["\s]*[=:]["\s]*([A-Z0-9]{20})',
            ],
            'google_api': [
                r'AIza[0-9A-Za-z\\-_]{35}',
            ],
            'firebase': [
                r'[0-9]+-[0-9A-Za-z_]{32}\\.apps\\.googleusercontent\\.com',
            ],
            'stripe': [
                r'sk_live_[0-9a-zA-Z]{24}',
                r'pk_live_[0-9a-zA-Z]{24}',
            ]
        }
        
        for key_type, patterns in key_patterns.items():
            for pattern in patterns:
                matches = re.findall(pattern, content)
                for match in matches:
                    keys.append({
                        'type': key_type,
                        'value': match,
                        'url': url,
                        'content_type': content_type,
                        'pattern': pattern
                    })
        
        return keys

    def extract_internal_links(self, html_content: str, base_url: str) -> Set[str]:
        """Extract all internal links from HTML content"""
        soup = BeautifulSoup(html_content, 'html.parser')
        internal_links = set()
        base_domain = urlparse(base_url).netloc
        
        for link in soup.find_all('a', href=True):
            href = link.get('href')
            if href:
                absolute_url = urljoin(base_url, href)
                parsed_url = urlparse(absolute_url)
                
                # Only include internal links
                if parsed_url.netloc == base_domain or not parsed_url.netloc:
                    # Remove fragments and clean URL
                    clean_url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"
                    if parsed_url.query:
                        clean_url += f"?{parsed_url.query}"
                    internal_links.add(clean_url)
        
        return internal_links

    def download_file(self, url, max_size=10*1024*1024):  # 10MB limit
        """Download a single file"""
        try:
            response = self.session.get(url, timeout=10, stream=True)
            response.raise_for_status()

            # Check file size
            content_length = response.headers.get('content-length')
            if content_length and int(content_length) > max_size:
                print(f"File too large: {url}")
                return None

            content = b''
            for chunk in response.iter_content(chunk_size=8192):
                content += chunk
                if len(content) > max_size:
                    print(f"File too large while downloading: {url}")
                    return None

            return {
                'content': content,
                'content_type': response.headers.get('content-type', ''),
                'url': url
            }
        except Exception as e:
            print(f"Error downloading {url}: {str(e)}")
            return None

    def extract_resources(self, html_content, base_url):
        """Extract ALL possible resource URLs from HTML - COMPREHENSIVE extraction"""
        soup = BeautifulSoup(html_content, 'html.parser')
        resources = set()

        # CSS files
        for link in soup.find_all('link', rel='stylesheet'):
            href = link.get('href') if link else None
            if href:
                resources.add(urljoin(base_url, str(href)))

        # JavaScript files
        for script in soup.find_all('script', src=True):
            src = script.get('src') if script else None
            if src:
                resources.add(urljoin(base_url, str(src)))

        # All images - img, picture, source elements
        for img in soup.find_all(['img', 'source']):
            for attr in ['src', 'srcset', 'data-src', 'data-srcset']:
                src = img.get(attr) if img else None
                if src:
                    # Handle srcset with multiple URLs
                    urls = re.findall(r'(\S+?)(?:\s+\d+[wx])?(?:,|$)', str(src))
                    for url in urls:
                        resources.add(urljoin(base_url, url.strip()))
        
        # Video and audio sources
        for media in soup.find_all(['video', 'audio', 'source']):
            for attr in ['src', 'poster']:
                src = media.get(attr) if media else None
                if src:
                    resources.add(urljoin(base_url, str(src)))
        
        # All link relations (fonts, preload, prefetch, dns-prefetch, etc.)
        for link in soup.find_all('link'):
            href = link.get('href') if link else None
            if href:
                resources.add(urljoin(base_url, str(href)))
        
        # Meta tags with URLs
        for meta in soup.find_all('meta'):
            content = meta.get('content') if meta else None
            if content and ('http://' in str(content) or 'https://' in str(content) or str(content).startswith('/')):
                # Extract URLs from meta content
                meta_urls = re.findall(r'https?://[^\s]+|/[^\s]*', str(content))
                for url in meta_urls:
                    resources.add(urljoin(base_url, url))

        # Object and embed elements
        for obj in soup.find_all(['object', 'embed', 'iframe']):
            for attr in ['src', 'data']:
                src = obj.get(attr) if obj else None
                if src:
                    resources.add(urljoin(base_url, str(src)))

        # All inline CSS url() references
        for element in soup.find_all(style=True):
            style_content = element.get('style', '')
            css_urls = re.findall(r'url\(["\']?([^"\']+)["\']?\)', style_content)
            for css_url in css_urls:
                resources.add(urljoin(base_url, css_url))

        # Inline styles in <style> tags
        for style in soup.find_all('style'):
            style_content = style.string if style and style.string else None
            if style_content:
                css_urls = re.findall(r'url\(["\']?([^"\']+)["\']?\)', str(style_content))
                for css_url in css_urls:
                    resources.add(urljoin(base_url, css_url))

        # JavaScript dynamic imports and resource loading patterns
        for script in soup.find_all('script'):
            script_content = script.string if script and script.string else None
            if script_content:
                # Common JS resource loading patterns
                js_patterns = [
                    r'import\s+[^"\']*["\']([^"\']+)["\']',
                    r'require\(["\']([^"\']+)["\']\)',
                    r'fetch\(["\']([^"\']+)["\']\)',
                    r'\.load\(["\']([^"\']+)["\']\)',
                    r'src\s*=\s*["\']([^"\']+)["\']',
                    r'href\s*=\s*["\']([^"\']+)["\']',
                    r'url\(["\']?([^"\']+)["\']?\)',
                    r'["\']([^"\']*\.(js|css|json|xml|txt|woff|woff2|ttf|otf|eot|png|jpg|jpeg|gif|svg|ico|webp)[^"\']*)["\']'
                ]
                
                for pattern in js_patterns:
                    matches = re.findall(pattern, str(script_content), re.IGNORECASE)
                    for match in matches:
                        if isinstance(match, tuple):
                            match = match[0]
                        if match and not match.startswith(('http', 'data:', 'blob:')):
                            resources.add(urljoin(base_url, match))

        # Data attributes that might contain URLs
        for element in soup.find_all():
            for attr_name, attr_value in element.attrs.items() if hasattr(element, 'attrs') else []:
                if ('data-' in attr_name or 'href' in attr_name or 'src' in attr_name) and attr_value:
                    if isinstance(attr_value, str) and (attr_value.startswith('/') or 'http' in attr_value):
                        resources.add(urljoin(base_url, attr_value))

        return list(resources)

    def extract_css_resources(self, css_content: str, css_url: str) -> List[str]:
        """Extract resources from CSS content"""
        resources = []
        
        # @import statements
        import_matches = re.findall(r'@import\s+["\']([^"\']+)["\']', css_content)
        for match in import_matches:
            resources.append(urljoin(css_url, match))
        
        # url() references
        url_matches = re.findall(r'url\(["\']?([^"\']+)["\']?\)', css_content)
        for match in url_matches:
            resources.append(urljoin(css_url, match))
        
        # Font-face src
        font_matches = re.findall(r'src:\s*[^;]*url\(["\']?([^"\']+)["\']?\)', css_content)
        for match in font_matches:
            resources.append(urljoin(css_url, match))
            
        return resources

    def discover_common_files(self, base_url: str) -> List[str]:
        """Discover common web files and directories"""
        common_files = [
            'robots.txt', 'sitemap.xml', 'sitemap.txt', 'humans.txt', 
            'manifest.json', 'sw.js', 'service-worker.js',
            '.well-known/security.txt', '.well-known/change-password',
            'favicon.ico', 'apple-touch-icon.png', 'browserconfig.xml',
            'crossdomain.xml', 'ads.txt', 'app-ads.txt',
            'package.json', 'composer.json', 'bower.json',
            'webpack.config.js', 'gulpfile.js', 'gruntfile.js',
            'tsconfig.json', '.eslintrc', '.babelrc',
            'api/', 'assets/', 'static/', 'public/', 'dist/', 'build/',
            'js/', 'css/', 'images/', 'img/', 'fonts/', 'font/',
            'vendor/', 'lib/', 'libs/', 'node_modules/',
            'admin/', 'api/v1/', 'api/v2/', 'graphql/', 'rest/',
            '.env', '.env.example', 'config.js', 'config.json'
        ]
        
        return [urljoin(base_url, path) for path in common_files]

    def download_website(self, url, max_depth=3):
        """Download entire website with recursive crawling"""
        self.base_url = url
        self.downloaded_files = []
        self.visited_urls = set()
        self.found_keys = []
        self.max_depth = max_depth
        
        # Start recursive crawling with time tracking
        self.start_time = time.time()
        self._crawl_page(url, depth=0)
        
        print(f"Total files downloaded: {len(self.downloaded_files)}")
        print(f"Total keys/secrets found: {len(self.found_keys)}")
        
        return self.downloaded_files

    def _crawl_page(self, url: str, depth: int):
        """Recursively crawl and download pages"""
        if depth > self.max_depth or url in self.visited_urls:
            return
        
        if urlparse(url).netloc != urlparse(self.base_url).netloc:
            return  # Skip external domains
            
        self.visited_urls.add(url)
        print(f"Crawling (depth {depth}): {url}")
        
        # Download current page
        page_file = self.download_file(url)
        if not page_file:
            return

        # Generate filename and organize by language
        parsed_url = urlparse(url)
        if depth == 0:
            base_filename = f"index{self.get_file_extension(url, page_file['content_type'])}"
        else:
            page_path = parsed_url.path.strip('/').replace('/', '_') or 'page'
            base_filename = f"{page_path}{self.get_file_extension(url, page_file['content_type'])}"
            base_filename = self.clean_filename(base_filename)

        # Detect language and organize
        lang_info = self.detect_language_and_organize(base_filename, page_file['content_type'], page_file['content'])
        organized_filename = f"{lang_info['folder']}/{base_filename}"
        
        # Update language statistics  
        self.language_stats[lang_info['language']] += 1

        # Check limits before adding file
        file_size = len(page_file['content'])
        if self.total_size_bytes + file_size > self.max_total_size:
            print(f"Total size limit reached ({self.max_total_size/1024/1024}MB). Stopping crawl.")
            return
        
        if len(self.downloaded_files) >= self.max_files:
            print(f"File count limit reached ({self.max_files}). Stopping crawl.")
            return
            
        self.total_size_bytes += file_size
        self.downloaded_files.append({
            'filename': organized_filename,
            'content': page_file['content'],
            'url': url,
            'language': lang_info['language'],
            'folder': lang_info['folder']
        })

        # Extract keys from content
        try:
            content_str = page_file['content'].decode('utf-8', errors='ignore')
            keys = self.extract_keys_from_content(content_str, url, page_file['content_type'])
            self.found_keys.extend(keys)
        except Exception as e:
            print(f"Error extracting keys from {url}: {str(e)}")

        # Process HTML pages for resources and internal links
        if 'text/html' in page_file['content_type']:
            try:
                content_str = page_file['content'].decode('utf-8', errors='ignore')
                
                # COMPREHENSIVE RESOURCE DISCOVERY
                all_resources = set()
                
                # 1. Extract resources from HTML
                html_resources = self.extract_resources(page_file['content'], url)
                all_resources.update(html_resources)
                
                # 2. Discover common framework and configuration files
                common_resources = self.discover_common_files(url)
                all_resources.update(common_resources)
                
                print(f"Found {len(all_resources)} total resources for {url}")

                for i, resource_url in enumerate(all_resources):
                    if urlparse(resource_url).netloc != urlparse(url).netloc:
                        continue  # Skip external resources

                    if resource_url in self.visited_urls:
                        continue
                        
                    resource_file = self.download_file(resource_url)
                    if resource_file:
                        # Extract keys from resource files
                        try:
                            resource_content = resource_file['content'].decode('utf-8', errors='ignore')
                            resource_keys = self.extract_keys_from_content(resource_content, resource_url, resource_file['content_type'])
                            self.found_keys.extend(resource_keys)
                            
                            # Parse CSS files for additional resources
                            if 'text/css' in resource_file['content_type']:
                                css_resources = self.extract_css_resources(resource_content, resource_url)
                                for css_resource in css_resources:
                                    if css_resource not in self.visited_urls and urlparse(css_resource).netloc == urlparse(url).netloc:
                                        all_resources.add(css_resource)  # Add to queue for processing
                                        
                        except Exception:
                            pass  # Binary files, etc.
                        
                        # Create filename and organize by language
                        parsed_resource = urlparse(resource_url)
                        resource_name = os.path.basename(parsed_resource.path) or f"resource_{i}"
                        resource_name = self.clean_filename(resource_name)

                        if not os.path.splitext(resource_name)[1]:
                            resource_name += self.get_file_extension(resource_url, resource_file['content_type'])

                        # Detect language and organize
                        lang_info = self.detect_language_and_organize(resource_name, resource_file['content_type'], resource_file['content'])
                        organized_resource_name = f"{lang_info['folder']}/{resource_name}"
                        
                        # Update language statistics
                        self.language_stats[lang_info['language']] += 1

                        # Check limits before adding resource file
                        resource_size = len(resource_file['content'])
                        if self.total_size_bytes + resource_size > self.max_total_size:
                            print(f"Total size limit reached with resource {resource_url}. Skipping remaining resources.")
                            break
                        
                        if len(self.downloaded_files) >= self.max_files:
                            print(f"File count limit reached. Skipping remaining resources.")
                            break
                            
                        self.total_size_bytes += resource_size
                        self.downloaded_files.append({
                            'filename': organized_resource_name,
                            'content': resource_file['content'],
                            'url': resource_url,
                            'language': lang_info['language'],
                            'folder': lang_info['folder']
                        })
                        
                    self.visited_urls.add(resource_url)
                    time.sleep(0.2)  # Faster since we're getting everything

                # Find and crawl internal links
                internal_links = self.extract_internal_links(content_str, url)
                for link in internal_links:
                    if link not in self.visited_urls:
                        self._crawl_page(link, depth + 1)
                        time.sleep(0.5)  # Be respectful
                        
            except Exception as e:
                print(f"Error processing HTML for {url}: {str(e)}")

    def create_zip(self, website_name):
        """Create ZIP file with all downloaded files and keys report"""
        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Add all downloaded files
            for file_info in self.downloaded_files:
                zip_file.writestr(file_info['filename'], file_info['content'])
                
            # Add keys report if any keys were found
            if self.found_keys:
                keys_report = {
                    'summary': {
                        'total_keys_found': len(self.found_keys),
                        'types': list(set(key['type'] for key in self.found_keys)),
                        'urls_with_keys': list(set(key['url'] for key in self.found_keys))
                    },
                    'keys': self.found_keys
                }
                keys_json = json.dumps(keys_report, indent=2)
                zip_file.writestr('SECURITY_ANALYSIS.json', keys_json)
                
                # Create human-readable report
                report_lines = [
                    "SECURITY ANALYSIS REPORT",
                    "========================",
                    f"Total keys/secrets found: {len(self.found_keys)}",
                    "",
                    "KEY TYPES DISCOVERED:",
                ]
                
                key_types = defaultdict(int)
                for key in self.found_keys:
                    key_types[key['type']] += 1
                    
                for key_type, count in key_types.items():
                    report_lines.append(f"  - {key_type}: {count} instances")
                    
                report_lines.extend([
                    "",
                    "DETAILED FINDINGS:",
                    "==================",
                ])
                
                for i, key in enumerate(self.found_keys, 1):
                    report_lines.extend([
                        f"{i}. Type: {key['type']}",
                        f"   URL: {key['url']}",
                        f"   Value: {key['value'][:50]}{'...' if len(key['value']) > 50 else ''}",
                        f"   Content Type: {key['content_type']}",
                        ""
                    ])
                
                report_text = "\n".join(report_lines)
                zip_file.writestr('SECURITY_ANALYSIS.txt', report_text)

        zip_buffer.seek(0)
        return zip_buffer

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/download', methods=['POST'])
def download_website():
    try:
        data = request.get_json()
        url = data.get('url')
        depth = data.get('depth', 3)  # Default to 3 if not provided

        if not url:
            return jsonify({'success': False, 'error': 'URL is required'})

        # Validate depth
        try:
            depth = int(depth)
            if depth < 1 or depth > 10:
                return jsonify({'success': False, 'error': 'Depth must be between 1 and 10'})
        except (ValueError, TypeError):
            depth = 3

        # Validate URL format
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url

        downloader = WebsiteDownloader()
        files = downloader.download_website(url, max_depth=depth)

        if not files:
            return jsonify({'success': False, 'error': 'Hiç dosya indirilemedi'})

        # Create ZIP file
        website_name = urlparse(url).netloc.replace('.', '_')
        zip_filename = f"{website_name}_website.zip"

        # Save ZIP to downloads folder
        os.makedirs('downloads', exist_ok=True)
        zip_path = os.path.join('downloads', zip_filename)

        with open(zip_path, 'wb') as f:
            zip_buffer = downloader.create_zip(website_name)
            f.write(zip_buffer.read())

        total_size = sum(len(f['content']) for f in files)
        size_mb = round(total_size / (1024*1024), 2)

        return jsonify({
            'success': True,
            'url': url,
            'files_count': len(files),
            'total_size': f"{size_mb} MB",
            'zip_file': zip_filename,
            'keys_found': len(downloader.found_keys),
            'key_types': list(set(key['type'] for key in downloader.found_keys)) if downloader.found_keys else [],
            'languages_detected': dict(downloader.language_stats),
            'crawl_depth': depth
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/download_zip/<filename>')
def download_zip(filename):
    try:
        zip_path = os.path.join('downloads', filename)
        if os.path.exists(zip_path):
            return send_file(zip_path, as_attachment=True, download_name=filename)
        else:
            return "Dosya bulunamadı", 404
    except Exception as e:
        return f"Hata: {str(e)}", 500

if __name__ == '__main__':
    # Create downloads directory
    os.makedirs('downloads', exist_ok=True)
    app.run(host='0.0.0.0', port=5000, debug=False)