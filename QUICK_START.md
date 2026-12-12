# 🚀 Quick Start Guide - Delivery System

## ⚡ 5 Minutes Setup

### Step 1: Run Migration (30 seconds)
```bash
source venv/bin/activate
python manage.py migrate
```

### Step 2: Setup Initial Data (30 seconds)
```bash
python setup_delivery_system.py
```

### Step 3: Add Your First Shop Location (2 minutes)
1. Open Admin Panel: http://localhost:8000/admin
2. Go to **Shops**
3. Click on your shop
4. Go to **Location Information** tab
5. Add coordinates:
   - **Latitude**: 23.8103 (example: Mirpur, Dhaka)
   - **Longitude**: 90.4125
6. Click **Save**

**How to get coordinates?**
- Open Google Maps
- Search your shop address
- Right-click on the location
- Click "What's here?"
- Copy the coordinates (e.g., 23.8103, 90.4125)

### Step 4: Add Your First Rider (2 minutes)
1. Go to **Users** → Add User
   - Username: rider1
   - Password: (set password)
   - First name: Karim
   - Last name: Mia
   - Save

2. Go to **Riders** → Add Rider
   - User: rider1
   - NID: 1234567890
   - Phone: 01712345678
   - Driving License: DL123456
   - Bike Registration: DHAKA-123456
   - Is Active: ✓
   - Save

### Step 5: Test with an Order (30 seconds)
1. Go to **Orders**
2. Click on any order
3. Go to **Location & Distance** tab
4. Add customer location:
   - Customer Latitude: 23.7465 (example: Dhanmondi)
   - Customer Longitude: 90.3763
5. Save

**Result:** Distance and delivery charge calculated automatically! ✨

---

## 🎯 Common Tasks

### Assign Rider to Orders
1. Go to **Orders**
2. Select orders (checkbox)
3. Actions → "Assign rider to selected orders"
4. Select rider
5. Click "Assign Rider"

### Mark Order as Delivered
1. Go to **Orders**
2. Select orders
3. Actions → "Mark selected orders as delivered"
4. Click "Go"

**Result:** Rider earning automatically calculated! 💰

### View Rider Earnings
1. Go to **Rider Earnings**
2. Filter by rider or date
3. See earning breakdown

---

## 📊 Quick Configuration

### Set Distance Charges
1. Go to **Distance Slabs**
2. Default slabs already created:
   - 0-5 km: +৳0
   - 5-10 km: +৳20
   - 10-15 km: +৳40
3. Modify as needed

### Set Base Delivery Charges
1. Go to **Store Settings**
2. Set:
   - Inside Dhaka: ৳60
   - Outside Dhaka: ৳130
3. Save

### Enable Surge Pricing (Optional)
1. Go to **Surge Policies**
2. Select a policy (e.g., Peak Hour)
3. Check "Is Active"
4. Save

---

## 🧪 Test Everything

```bash
python test_delivery_system.py
```

This will test:
- ✅ Distance calculation
- ✅ Delivery charge calculation
- ✅ Rider earning calculation
- ✅ Complete workflow

---

## 📱 Real-World Example

### Scenario: Customer orders from your shop

**Shop Location:**
- Name: Fresh Mart
- Location: Mirpur, Dhaka
- Coordinates: 23.8103, 90.4125

**Customer Location:**
- Name: Rahim Ahmed
- Location: Dhanmondi, Dhaka
- Coordinates: 23.7465, 90.3763

**What Happens:**
1. Customer places order
2. System calculates distance: **8.5 km**
3. System calculates delivery charge: **৳80**
   - Base: ৳60
   - Additional (5-10km slab): +৳20
4. Admin assigns rider: **Karim Mia**
5. Rider delivers order
6. Admin marks as delivered
7. System calculates rider earning: **৳91**
   - Base payout (70%): ৳56
   - Distance bonus (3.5 extra km): ৳35
   - Total: ৳91

---

## 🎓 Learn More

- **Full Guide (English)**: Read `DELIVERY_SYSTEM_GUIDE.md`
- **বাংলা গাইড**: Read `BANGLA_GUIDE.md`
- **Implementation Details**: Read `IMPLEMENTATION_SUMMARY.md`

---

## ⚠️ Troubleshooting

### Distance not calculating?
- ✅ Check shop has latitude/longitude
- ✅ Check order has customer_latitude/longitude
- ✅ Run migration: `python manage.py migrate`

### Rider earning not created?
- ✅ Check order status is "delivered"
- ✅ Check rider is assigned
- ✅ Check delivery_fee is set

### Need help?
- Check the detailed guides
- Run test script: `python test_delivery_system.py`

---

## 🎉 You're Ready!

Your delivery management system is now set up and ready to use!

**Next Steps:**
1. Add all your shop locations
2. Add all your riders
3. Start taking orders with customer locations
4. Assign riders and track deliveries
5. Monitor earnings and performance

**Happy Delivering! 🚚💨**
