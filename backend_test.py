import requests
import sys
import json
from datetime import datetime

class SoniaBajwaArtAPITester:
    def __init__(self, base_url="https://creative-canvas-296.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.token = None
        self.tests_run = 0
        self.tests_passed = 0
        self.failed_tests = []
        self.passed_tests = []

    def log_result(self, test_name, success, details=""):
        """Log test results"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            self.passed_tests.append(test_name)
            print(f"✅ {test_name} - PASSED")
        else:
            self.failed_tests.append({"test": test_name, "details": details})
            print(f"❌ {test_name} - FAILED: {details}")

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        test_headers = {'Content-Type': 'application/json'}
        
        if self.token:
            test_headers['Authorization'] = f'Bearer {self.token}'
        if headers:
            test_headers.update(headers)

        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=test_headers, timeout=10)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=test_headers, timeout=10)
            elif method == 'DELETE':
                response = requests.delete(url, headers=test_headers, timeout=10)

            success = response.status_code == expected_status
            details = f"Expected {expected_status}, got {response.status_code}"
            
            if not success:
                try:
                    error_detail = response.json()
                    details += f" - {error_detail}"
                except:
                    details += f" - {response.text[:200]}"
            
            self.log_result(name, success, details if not success else "")
            
            if success:
                try:
                    return True, response.json()
                except:
                    return True, {}
            else:
                return False, {}

        except Exception as e:
            self.log_result(name, False, f"Exception: {str(e)}")
            return False, {}

    def test_root_endpoint(self):
        """Test API root endpoint"""
        return self.run_test("API Root", "GET", "", 200)

    def test_seed_data(self):
        """Test seeding initial data"""
        return self.run_test("Seed Data", "POST", "seed", 200)

    def test_admin_login(self):
        """Test admin login"""
        success, response = self.run_test(
            "Admin Login",
            "POST",
            "auth/login",
            200,
            data={"email": "admin@soniabajwaart.com", "password": "SoniaArt2024!"}
        )
        if success and 'access_token' in response:
            self.token = response['access_token']
            return True
        return False

    def test_admin_login_invalid(self):
        """Test admin login with invalid credentials"""
        return self.run_test(
            "Admin Login Invalid",
            "POST",
            "auth/login",
            401,
            data={"email": "wrong@email.com", "password": "wrongpass"}
        )

    def test_verify_token(self):
        """Test token verification"""
        if not self.token:
            self.log_result("Verify Token", False, "No token available")
            return False
        return self.run_test("Verify Token", "GET", "auth/verify", 200)

    def test_get_paintings(self):
        """Test getting all paintings"""
        return self.run_test("Get All Paintings", "GET", "paintings", 200)

    def test_get_paintings_by_category(self):
        """Test getting paintings by category"""
        categories = ["Oil", "Acrylic", "Watercolor", "Mixed Media", "Other"]
        all_passed = True
        for category in categories:
            success, _ = self.run_test(
                f"Get Paintings - {category}",
                "GET",
                f"paintings?category={category}",
                200
            )
            if not success:
                all_passed = False
        return all_passed

    def test_get_single_painting(self):
        """Test getting a single painting"""
        # First get all paintings to get an ID
        success, paintings = self.run_test("Get Paintings for ID", "GET", "paintings", 200)
        if success and paintings and len(paintings) > 0:
            painting_id = paintings[0]['id']
            return self.run_test(
                "Get Single Painting",
                "GET",
                f"paintings/{painting_id}",
                200
            )
        else:
            self.log_result("Get Single Painting", False, "No paintings available to test")
            return False

    def test_create_painting(self):
        """Test creating a new painting (admin only)"""
        if not self.token:
            self.log_result("Create Painting", False, "No admin token")
            return False
        
        new_painting = {
            "title": "Test Painting",
            "description": "A test painting for API testing",
            "category": "Oil",
            "image_url": "https://example.com/test.jpg",
            "price": 299.99,
            "is_available": True
        }
        
        success, response = self.run_test(
            "Create Painting",
            "POST",
            "paintings",
            200,
            data=new_painting
        )
        
        if success and 'id' in response:
            self.created_painting_id = response['id']
            return True
        return False

    def test_update_painting(self):
        """Test updating a painting (admin only)"""
        if not self.token:
            self.log_result("Update Painting", False, "No admin token")
            return False
            
        if not hasattr(self, 'created_painting_id'):
            self.log_result("Update Painting", False, "No painting ID to update")
            return False
        
        update_data = {
            "title": "Updated Test Painting",
            "price": 399.99
        }
        
        return self.run_test(
            "Update Painting",
            "PUT",
            f"paintings/{self.created_painting_id}",
            200,
            data=update_data
        )

    def test_delete_painting(self):
        """Test deleting a painting (admin only)"""
        if not self.token:
            self.log_result("Delete Painting", False, "No admin token")
            return False
            
        if not hasattr(self, 'created_painting_id'):
            self.log_result("Delete Painting", False, "No painting ID to delete")
            return False
        
        return self.run_test(
            "Delete Painting",
            "DELETE",
            f"paintings/{self.created_painting_id}",
            200
        )

    def test_create_custom_order(self):
        """Test creating a custom order"""
        custom_order = {
            "customer_name": "Test Customer",
            "customer_email": "test@example.com",
            "customer_phone": "123-456-7890",
            "color_type": "oil",
            "size": "medium",
            "description": "A beautiful landscape painting with mountains and trees"
        }
        
        success, response = self.run_test(
            "Create Custom Order",
            "POST",
            "orders/custom",
            200,
            data=custom_order
        )
        
        if success and 'id' in response:
            self.created_order_id = response['id']
            return True
        return False

    def test_get_custom_orders(self):
        """Test getting custom orders (admin only)"""
        if not self.token:
            self.log_result("Get Custom Orders", False, "No admin token")
            return False
        
        return self.run_test("Get Custom Orders", "GET", "orders/custom", 200)

    def test_update_order_status(self):
        """Test updating custom order status (admin only)"""
        if not self.token:
            self.log_result("Update Order Status", False, "No admin token")
            return False
            
        if not hasattr(self, 'created_order_id'):
            self.log_result("Update Order Status", False, "No order ID to update")
            return False
        
        return self.run_test(
            "Update Order Status",
            "PUT",
            f"orders/custom/{self.created_order_id}/status?status=accepted",
            200
        )

    def test_create_purchase(self):
        """Test creating a purchase"""
        # First get a painting ID
        success, paintings = self.run_test("Get Paintings for Purchase", "GET", "paintings", 200)
        if not success or not paintings or len(paintings) == 0:
            self.log_result("Create Purchase", False, "No paintings available")
            return False
        
        painting_id = paintings[0]['id']
        purchase_data = {
            "painting_id": painting_id,
            "customer_name": "Test Buyer",
            "customer_email": "buyer@example.com",
            "customer_phone": "987-654-3210"
        }
        
        success, response = self.run_test(
            "Create Purchase",
            "POST",
            "purchases",
            200,
            data=purchase_data
        )
        
        if success and 'id' in response:
            self.created_purchase_id = response['id']
            return True
        return False

    def test_get_purchases(self):
        """Test getting purchases (admin only)"""
        if not self.token:
            self.log_result("Get Purchases", False, "No admin token")
            return False
        
        return self.run_test("Get Purchases", "GET", "purchases", 200)

    def test_update_purchase_status(self):
        """Test updating purchase status (admin only)"""
        if not self.token:
            self.log_result("Update Purchase Status", False, "No admin token")
            return False
            
        if not hasattr(self, 'created_purchase_id'):
            self.log_result("Update Purchase Status", False, "No purchase ID to update")
            return False
        
        return self.run_test(
            "Update Purchase Status",
            "PUT",
            f"purchases/{self.created_purchase_id}/status?status=paid",
            200
        )

    def test_contact_info(self):
        """Test getting contact information"""
        success, response = self.run_test("Get Contact Info", "GET", "contact", 200)
        
        if success:
            expected_fields = ["email", "phone", "address"]
            for field in expected_fields:
                if field not in response:
                    self.log_result(f"Contact Info - {field}", False, f"Missing {field} field")
                    return False
            
            # Verify correct contact details
            if response.get("email") != "bajwahomegoods@gmail.com":
                self.log_result("Contact Info - Email", False, f"Wrong email: {response.get('email')}")
                return False
            
            if response.get("phone") != "724-272-8378":
                self.log_result("Contact Info - Phone", False, f"Wrong phone: {response.get('phone')}")
                return False
                
            return True
        return False

    def run_all_tests(self):
        """Run all API tests"""
        print("🚀 Starting Sonia Bajwa Art API Tests")
        print("=" * 50)
        
        # Basic API tests
        self.test_root_endpoint()
        self.test_seed_data()
        
        # Auth tests
        self.test_admin_login()
        self.test_admin_login_invalid()
        self.test_verify_token()
        
        # Painting tests
        self.test_get_paintings()
        self.test_get_paintings_by_category()
        self.test_get_single_painting()
        
        # Admin painting operations
        self.test_create_painting()
        self.test_update_painting()
        self.test_delete_painting()
        
        # Custom order tests
        self.test_create_custom_order()
        self.test_get_custom_orders()
        self.test_update_order_status()
        
        # Purchase tests
        self.test_create_purchase()
        self.test_get_purchases()
        self.test_update_purchase_status()
        
        # Contact info test
        self.test_contact_info()
        
        # Print summary
        print("\n" + "=" * 50)
        print(f"📊 Test Results: {self.tests_passed}/{self.tests_run} passed")
        
        if self.failed_tests:
            print("\n❌ Failed Tests:")
            for failed in self.failed_tests:
                print(f"   - {failed['test']}: {failed['details']}")
        
        if self.passed_tests:
            print(f"\n✅ Passed Tests ({len(self.passed_tests)}):")
            for passed in self.passed_tests:
                print(f"   - {passed}")
        
        return self.tests_passed == self.tests_run

def main():
    tester = SoniaBajwaArtAPITester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())