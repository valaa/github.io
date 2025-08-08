import requests
import sys
import json
import os
from datetime import datetime
import tempfile
from PIL import Image
import io
import xml.etree.ElementTree as ET

class PIMSystemTester:
    def __init__(self, base_url="https://4f264f34-7485-40af-8518-19c2a31d3014.preview.emergentagent.com/api"):
        self.base_url = base_url
        self.tests_run = 0
        self.tests_passed = 0
        self.created_category_id = None
        self.created_product_id = None
        self.created_products = []  # Track multiple products for brand testing
        self.uploaded_instruction_url = None

    def run_test(self, name, method, endpoint, expected_status, data=None, files=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}"
        headers = {}
        
        if files is None:
            headers['Content-Type'] = 'application/json'

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers)
            elif method == 'POST':
                if files:
                    response = requests.post(url, data=data, files=files)
                else:
                    response = requests.post(url, json=data, headers=headers)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    print(f"   Response: {json.dumps(response_data, indent=2, ensure_ascii=False)}")
                    return True, response_data
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   Error: {json.dumps(error_data, indent=2, ensure_ascii=False)}")
                except:
                    print(f"   Error: {response.text}")
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_stats(self):
        """Test statistics endpoint"""
        success, response = self.run_test(
            "Get Statistics",
            "GET",
            "stats",
            200
        )
        return success

    def test_create_category_with_characteristics(self):
        """Test creating category with characteristics as requested"""
        category_data = {
            "name": "Смартфоны",
            "description": "Мобильные телефоны и смартфоны",
            "characteristics": [
                {
                    "name": "Диагональ экрана",
                    "type": "number",
                    "required": True,
                    "unit": "дюйм"
                },
                {
                    "name": "Операционная система",
                    "type": "select",
                    "required": False,
                    "options": ["iOS", "Android", "Windows"]
                },
                {
                    "name": "Водозащита",
                    "type": "boolean",
                    "required": False
                }
            ]
        }
        
        success, response = self.run_test(
            "Create Category with Characteristics",
            "POST",
            "categories",
            200,
            data=category_data
        )
        
        if success and 'id' in response:
            self.created_category_id = response['id']
            print(f"   Created category ID: {self.created_category_id}")
            
            # Verify characteristics were saved
            if 'characteristics' in response and len(response['characteristics']) == 3:
                print("   ✅ All 3 characteristics saved correctly")
                for char in response['characteristics']:
                    print(f"      - {char['name']} ({char['type']})")
            else:
                print("   ❌ Characteristics not saved correctly")
                return False
        
        return success

    def test_create_products_with_brands(self):
        """Test creating products with different brands for XML export testing"""
        products_data = [
            {
                "name": "iPhone 15 Pro",
                "description": "Флагманский смартфон Apple",
                "price": 99990,
                "sku": "IPHONE15PRO-256",
                "brand": "Apple",
                "status": "active",
                "category_id": self.created_category_id,
                "characteristic_values": {
                    # We'll need to get the actual characteristic IDs from the category
                }
            },
            {
                "name": "Samsung Galaxy S24",
                "description": "Флагманский смартфон Samsung",
                "price": 79990,
                "sku": "GALAXY-S24-128",
                "brand": "Samsung",
                "status": "active",
                "category_id": self.created_category_id,
                "characteristic_values": {}
            },
            {
                "name": "iPhone 14",
                "description": "Смартфон Apple предыдущего поколения",
                "price": 69990,
                "sku": "IPHONE14-128",
                "brand": "Apple",
                "status": "active",
                "category_id": self.created_category_id,
                "characteristic_values": {}
            }
        ]
        
        # First get the category to extract characteristic IDs
        if self.created_category_id:
            success, category_response = self.run_test(
                "Get Category for Characteristics",
                "GET",
                f"categories/{self.created_category_id}",
                200
            )
            
            if success and 'characteristics' in category_response:
                characteristics = category_response['characteristics']
                char_map = {char['name']: char['id'] for char in characteristics}
                
                # Add characteristic values to first product
                if 'Диагональ экрана' in char_map:
                    products_data[0]['characteristic_values'][char_map['Диагональ экрана']] = 6.1
                if 'Операционная система' in char_map:
                    products_data[0]['characteristic_values'][char_map['Операционная система']] = "iOS"
                if 'Водозащита' in char_map:
                    products_data[0]['characteristic_values'][char_map['Водозащита']] = True
                
                # Add some values to Samsung product
                if 'Диагональ экрана' in char_map:
                    products_data[1]['characteristic_values'][char_map['Диагональ экрана']] = 6.2
                if 'Операционная система' in char_map:
                    products_data[1]['characteristic_values'][char_map['Операционная система']] = "Android"
                if 'Водозащита' in char_map:
                    products_data[1]['characteristic_values'][char_map['Водозащита']] = True
        
        all_success = True
        for i, product_data in enumerate(products_data):
            success, response = self.run_test(
                f"Create Product {i+1} ({product_data['brand']})",
                "POST",
                "products",
                200,
                data=product_data
            )
            
            if success and 'id' in response:
                self.created_products.append(response['id'])
                if i == 0:  # Keep first product as main created product
                    self.created_product_id = response['id']
                print(f"   Created product ID: {response['id']}")
            else:
                all_success = False
        
        return all_success

    def test_get_brands(self):
        """Test getting brands list"""
        success, response = self.run_test(
            "Get Brands List",
            "GET",
            "brands",
            200
        )
        
        if success and isinstance(response, list):
            print(f"   Found {len(response)} brands: {response}")
            expected_brands = ["Apple", "Samsung"]
            for brand in expected_brands:
                if brand in response:
                    print(f"   ✅ Brand '{brand}' found in list")
                else:
                    print(f"   ❌ Brand '{brand}' not found in list")
                    return False
        
        return success

    def test_upload_instruction(self):
        """Test uploading PDF instruction file"""
        # Create a simple PDF-like file (just for testing)
        pdf_content = b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n/Pages 2 0 R\n>>\nendobj\n2 0 obj\n<<\n/Type /Pages\n/Kids [3 0 R]\n/Count 1\n>>\nendobj\n3 0 obj\n<<\n/Type /Page\n/Parent 2 0 R\n/MediaBox [0 0 612 792]\n>>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000074 00000 n \n0000000120 00000 n \ntrailer\n<<\n/Size 4\n/Root 1 0 R\n>>\nstartxref\n179\n%%EOF"
        
        files = {
            'file': ('instruction_manual.pdf', io.BytesIO(pdf_content), 'application/pdf')
        }
        
        success, response = self.run_test(
            "Upload Instruction File",
            "POST",
            "upload/instruction",
            200,
            files=files
        )
        
        if success and 'url' in response:
            self.uploaded_instruction_url = response['url']
            print(f"   Uploaded instruction URL: {response['url']}")
            print(f"   File size: {response.get('file_size', 'unknown')} bytes")
            print(f"   MIME type: {response.get('mime_type', 'unknown')}")
        
        return success

    def test_attach_instruction_to_product(self):
        """Test attaching instruction to product"""
        if not self.created_product_id or not self.uploaded_instruction_url:
            print("⚠️  Skipping instruction attachment - missing product or instruction")
            return True
        
        # Use form data for instruction endpoint
        url = f"{self.base_url}/products/{self.created_product_id}/instructions"
        form_data = {
            'url': self.uploaded_instruction_url,
            'filename': 'instruction_manual.pdf',
            'file_size': len(b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n/Pages 2 0 R\n>>\nendobj\n2 0 obj\n<<\n/Type /Pages\n/Kids [3 0 R]\n/Count 1\n>>\nendobj\n3 0 obj\n<<\n/Type /Page\n/Parent 2 0 R\n/MediaBox [0 0 612 792]\n>>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000074 00000 n \n0000000120 00000 n \ntrailer\n<<\n/Size 4\n/Root 1 0 R\n>>\nstartxref\n179\n%%EOF"),
            'mime_type': 'application/pdf'
        }
        
        print(f"\n🔍 Testing Attach Instruction to Product...")
        print(f"   URL: {url}")
        
        try:
            response = requests.post(url, data=form_data)
            self.tests_run += 1
            
            if response.status_code == 200:
                print(f"✅ Passed - Status: {response.status_code}")
                self.tests_passed += 1
                try:
                    response_data = response.json()
                    print(f"   Response: {json.dumps(response_data, indent=2, ensure_ascii=False)}")
                except:
                    pass
                return True
            else:
                print(f"❌ Failed - Expected 200, got {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   Error: {json.dumps(error_data, indent=2, ensure_ascii=False)}")
                except:
                    print(f"   Error: {response.text}")
                return False
                
        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            self.tests_run += 1
            return False

    def test_xml_export_basic(self):
        """Test basic XML export without filters"""
        success, response = self.run_test(
            "XML Export - Basic (no filters)",
            "GET",
            "export/xml",
            200
        )
        
        if success:
            # Try to parse the XML to verify structure
            try:
                # The response should be XML text, not JSON
                print("   Attempting to parse XML response...")
                # We need to get the raw response text for XML
                xml_url = f"{self.base_url}/export/xml"
                xml_response = requests.get(xml_url)
                
                if xml_response.status_code == 200:
                    root = ET.fromstring(xml_response.text)
                    print(f"   ✅ Valid XML structure")
                    print(f"   Root element: {root.tag}")
                    print(f"   Total products in XML: {root.get('total', 'unknown')}")
                    
                    # Check for product elements
                    products = root.findall('product')
                    print(f"   Found {len(products)} product elements")
                    
                    if len(products) > 0:
                        first_product = products[0]
                        print(f"   First product ID: {first_product.get('id')}")
                        
                        # Check for expected elements
                        expected_elements = ['name', 'price', 'sku', 'brand', 'status']
                        for elem in expected_elements:
                            if first_product.find(elem) is not None:
                                print(f"   ✅ Found {elem} element")
                            else:
                                print(f"   ❌ Missing {elem} element")
                    
                    return True
                else:
                    print(f"   ❌ Failed to get XML - Status: {xml_response.status_code}")
                    return False
                    
            except ET.ParseError as e:
                print(f"   ❌ Invalid XML structure: {str(e)}")
                return False
            except Exception as e:
                print(f"   ❌ Error parsing XML: {str(e)}")
                return False
        
        return success

    def test_xml_export_with_brand_filter(self):
        """Test XML export with brand filter"""
        success, response = self.run_test(
            "XML Export - Apple products only",
            "GET",
            "export/xml?brands=Apple",
            200
        )
        
        if success:
            try:
                xml_url = f"{self.base_url}/export/xml?brands=Apple"
                xml_response = requests.get(xml_url)
                
                if xml_response.status_code == 200:
                    root = ET.fromstring(xml_response.text)
                    products = root.findall('product')
                    print(f"   Found {len(products)} Apple products in XML")
                    
                    # Verify all products are Apple brand
                    all_apple = True
                    for product in products:
                        brand_elem = product.find('brand')
                        if brand_elem is not None and brand_elem.text == 'Apple':
                            print(f"   ✅ Product {product.find('name').text} is Apple brand")
                        else:
                            print(f"   ❌ Product {product.find('name').text} is not Apple brand")
                            all_apple = False
                    
                    return all_apple
                else:
                    return False
                    
            except Exception as e:
                print(f"   ❌ Error testing brand filter: {str(e)}")
                return False
        
        return success

    def test_xml_export_with_category_filter(self):
        """Test XML export with category filter"""
        if not self.created_category_id:
            print("⚠️  Skipping category filter test - no category created")
            return True
            
        success, response = self.run_test(
            "XML Export - Category filter",
            "GET",
            f"export/xml?category_ids={self.created_category_id}",
            200
        )
        
        if success:
            try:
                xml_url = f"{self.base_url}/export/xml?category_ids={self.created_category_id}"
                xml_response = requests.get(xml_url)
                
                if xml_response.status_code == 200:
                    root = ET.fromstring(xml_response.text)
                    products = root.findall('product')
                    print(f"   Found {len(products)} products in category")
                    
                    # Check if products have category information
                    for product in products:
                        category_elem = product.find('category')
                        if category_elem is not None:
                            print(f"   ✅ Product has category: {category_elem.text}")
                        
                        # Check for characteristics
                        characteristics_elem = product.find('characteristics')
                        if characteristics_elem is not None:
                            chars = characteristics_elem.findall('characteristic')
                            print(f"   ✅ Product has {len(chars)} characteristics")
                        
                        # Check for instructions
                        instructions_elem = product.find('instructions')
                        if instructions_elem is not None:
                            instructions = instructions_elem.findall('instruction')
                            print(f"   ✅ Product has {len(instructions)} instructions")
                    
                    return True
                else:
                    return False
                    
            except Exception as e:
                print(f"   ❌ Error testing category filter: {str(e)}")
                return False
        
        return success

    def test_get_categories(self):
        """Test getting all categories"""
        success, response = self.run_test(
            "Get All Categories",
            "GET",
            "categories",
            200
        )
        return success

    def test_create_product(self):
        """Test product creation"""
        product_data = {
            "name": "iPhone 15",
            "description": "Смартфон Apple",
            "price": 89990,
            "sku": "IPHONE15-128",
            "status": "active"
        }
        
        # Add category if we created one
        if self.created_category_id:
            product_data["category_id"] = self.created_category_id
        
        success, response = self.run_test(
            "Create Product",
            "POST",
            "products",
            200,
            data=product_data
        )
        
        if success and 'id' in response:
            self.created_product_id = response['id']
            print(f"   Created product ID: {self.created_product_id}")
        
        return success

    def test_get_products(self):
        """Test getting all products"""
        success, response = self.run_test(
            "Get All Products",
            "GET",
            "products",
            200
        )
        return success

    def test_search_products(self):
        """Test product search functionality"""
        success, response = self.run_test(
            "Search Products",
            "GET",
            "products?search=iPhone",
            200
        )
        return success

    def test_filter_products_by_status(self):
        """Test product filtering by status"""
        success, response = self.run_test(
            "Filter Products by Status",
            "GET",
            "products?status=active",
            200
        )
        return success

    def test_upload_file(self):
        """Test file upload functionality"""
        # Create a simple test image
        img = Image.new('RGB', (100, 100), color='red')
        img_bytes = io.BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)
        
        files = {
            'file': ('test_image.png', img_bytes, 'image/png')
        }
        
        success, response = self.run_test(
            "Upload File",
            "POST",
            "upload",
            200,
            files=files
        )
        
        if success and 'url' in response:
            print(f"   Uploaded file URL: {response['url']}")
            
            # Test adding image to product if we have one
            if self.created_product_id:
                # Use form data for image endpoint
                url = f"{self.base_url}/products/{self.created_product_id}/images"
                form_data = {
                    'url': response['url'],
                    'alt_text': 'Test image',
                    'is_primary': 'true'
                }
                
                print(f"\n🔍 Testing Add Image to Product...")
                print(f"   URL: {url}")
                
                try:
                    img_response = requests.post(url, data=form_data)
                    if img_response.status_code == 200:
                        print(f"✅ Passed - Status: {img_response.status_code}")
                        self.tests_passed += 1
                        image_success = True
                    else:
                        print(f"❌ Failed - Expected 200, got {img_response.status_code}")
                        image_success = False
                    self.tests_run += 1
                except Exception as e:
                    print(f"❌ Failed - Error: {str(e)}")
                    image_success = False
                    self.tests_run += 1
                return success and image_success
        
        return success

    def test_update_product(self):
        """Test product update"""
        if not self.created_product_id:
            print("⚠️  Skipping product update test - no product created")
            return True
            
        update_data = {
            "name": "iPhone 15 Pro",
            "price": 99990
        }
        
        success, response = self.run_test(
            "Update Product",
            "PUT",
            f"products/{self.created_product_id}",
            200,
            data=update_data
        )
        return success

    def test_update_category(self):
        """Test category update"""
        if not self.created_category_id:
            print("⚠️  Skipping category update test - no category created")
            return True
            
        update_data = {
            "description": "Электронные устройства и гаджеты"
        }
        
        success, response = self.run_test(
            "Update Category",
            "PUT",
            f"categories/{self.created_category_id}",
            200,
            data=update_data
        )
        return success

    def test_get_single_product(self):
        """Test getting single product"""
        if not self.created_product_id:
            print("⚠️  Skipping single product test - no product created")
            return True
            
        success, response = self.run_test(
            "Get Single Product",
            "GET",
            f"products/{self.created_product_id}",
            200
        )
        return success

    def test_get_single_category(self):
        """Test getting single category"""
        if not self.created_category_id:
            print("⚠️  Skipping single category test - no category created")
            return True
            
        success, response = self.run_test(
            "Get Single Category",
            "GET",
            f"categories/{self.created_category_id}",
            200
        )
        return success

    def cleanup_test_data(self):
        """Clean up created test data"""
        print("\n🧹 Cleaning up test data...")
        
        # Delete all created products
        for product_id in self.created_products:
            success, _ = self.run_test(
                f"Delete Test Product {product_id}",
                "DELETE",
                f"products/{product_id}",
                200
            )
            
        if self.created_category_id:
            success, _ = self.run_test(
                "Delete Test Category",
                "DELETE",
                f"categories/{self.created_category_id}",
                200
            )

def main():
    print("🚀 Starting PIM System Backend API Testing")
    print("Testing new features: Category characteristics, Brands, XML export, Instructions")
    print("=" * 80)
    
    tester = PIMSystemTester()
    
    # Run all tests in logical order
    test_results = []
    
    # Basic functionality tests
    test_results.append(("Statistics", tester.test_stats()))
    
    # NEW FEATURE TESTS - Category with characteristics
    test_results.append(("Create Category with Characteristics", tester.test_create_category_with_characteristics()))
    test_results.append(("Get Categories", tester.test_get_categories()))
    
    # NEW FEATURE TESTS - Products with brands and characteristic values
    test_results.append(("Create Products with Brands", tester.test_create_products_with_brands()))
    test_results.append(("Get Products", tester.test_get_products()))
    
    # NEW FEATURE TESTS - Brands endpoint
    test_results.append(("Get Brands List", tester.test_get_brands()))
    
    # NEW FEATURE TESTS - Instructions upload and attachment
    test_results.append(("Upload Instruction File", tester.test_upload_instruction()))
    test_results.append(("Attach Instruction to Product", tester.test_attach_instruction_to_product()))
    
    # NEW FEATURE TESTS - XML Export with filters
    test_results.append(("XML Export - Basic", tester.test_xml_export_basic()))
    test_results.append(("XML Export - Brand Filter", tester.test_xml_export_with_brand_filter()))
    test_results.append(("XML Export - Category Filter", tester.test_xml_export_with_category_filter()))
    
    # Additional tests
    test_results.append(("Search Products", tester.test_search_products()))
    test_results.append(("Filter Products", tester.test_filter_products_by_status()))
    test_results.append(("File Upload", tester.test_upload_file()))
    
    # CRUD operations
    test_results.append(("Update Product", tester.test_update_product()))
    test_results.append(("Update Category", tester.test_update_category()))
    test_results.append(("Get Single Product", tester.test_get_single_product()))
    test_results.append(("Get Single Category", tester.test_get_single_category()))
    
    # Cleanup
    tester.cleanup_test_data()
    
    # Print final results
    print("\n" + "=" * 80)
    print("📊 FINAL TEST RESULTS")
    print("=" * 80)
    
    for test_name, result in test_results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\n📈 Summary: {tester.tests_passed}/{tester.tests_run} tests passed")
    
    # Highlight new feature test results
    new_feature_tests = [
        "Create Category with Characteristics",
        "Create Products with Brands", 
        "Get Brands List",
        "Upload Instruction File",
        "Attach Instruction to Product",
        "XML Export - Basic",
        "XML Export - Brand Filter", 
        "XML Export - Category Filter"
    ]
    
    print(f"\n🆕 NEW FEATURE TEST RESULTS:")
    print("-" * 40)
    new_feature_passed = 0
    new_feature_total = 0
    
    for test_name, result in test_results:
        if test_name in new_feature_tests:
            new_feature_total += 1
            if result:
                new_feature_passed += 1
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{status} - {test_name}")
    
    print(f"\n🎯 New Features: {new_feature_passed}/{new_feature_total} tests passed")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 All backend tests passed!")
        return 0
    else:
        print("⚠️  Some backend tests failed!")
        return 1

if __name__ == "__main__":
    sys.exit(main())