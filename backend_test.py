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

    def test_create_category(self):
        """Test category creation"""
        category_data = {
            "name": "Электроника",
            "description": "Электронные устройства"
        }
        
        success, response = self.run_test(
            "Create Category",
            "POST",
            "categories",
            200,
            data=category_data
        )
        
        if success and 'id' in response:
            self.created_category_id = response['id']
            print(f"   Created category ID: {self.created_category_id}")
        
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
        
        if self.created_product_id:
            success, _ = self.run_test(
                "Delete Test Product",
                "DELETE",
                f"products/{self.created_product_id}",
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
    print("=" * 60)
    
    tester = PIMSystemTester()
    
    # Run all tests in logical order
    test_results = []
    
    # Basic functionality tests
    test_results.append(("Statistics", tester.test_stats()))
    test_results.append(("Create Category", tester.test_create_category()))
    test_results.append(("Get Categories", tester.test_get_categories()))
    test_results.append(("Create Product", tester.test_create_product()))
    test_results.append(("Get Products", tester.test_get_products()))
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
    print("\n" + "=" * 60)
    print("📊 FINAL TEST RESULTS")
    print("=" * 60)
    
    for test_name, result in test_results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\n📈 Summary: {tester.tests_passed}/{tester.tests_run} tests passed")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 All backend tests passed!")
        return 0
    else:
        print("⚠️  Some backend tests failed!")
        return 1

if __name__ == "__main__":
    sys.exit(main())