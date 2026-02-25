import os

from flask import Flask, json, request

api = Flask(__name__)

products = {
  'ikea_bed': {
    'id': 'ikea_bed',
    'name': 'Ikea bed',
    'price': '$300',
  },
  'ikea_desk': {
    'id': 'ikea_desk',
    'name': 'Ikea desk',
    'price': '$250',
    'ordered_on': '20th Feb, 2025',
    'order_status': 'Out for delivery on 25th Feb, 2025'
  },
  'ikea_chair': {
    'id': 'ikea_chair',
    'name': 'Ikea chair',
    'price': '$100',
    'ordered_on': '20th Feb, 2025',
    'order_status': 'Delivered on 22nd Feb, 2025.',
    'refund_initiated': True,
    'refund_status': 'Processing refund. Might take 2-3 days to process.'
  },
  'ikea_bedsheet': {
    'id': 'ikea_bedsheet',
    'name': 'Ikea bedsheet',
    'price': '$50',
    'ordered_on': '20th Feb, 2025',
    'order_status': 'Delivered on 23rd Feb, 2025',
    'refund_initiated': False,
  }
}

"""
JSON schema for llms:
{
  "type": "object",
  "title": "GetAllProductInfoRequest",
  "description": "Get information about all products",
  "properties": {},
  "required": []
}
"""
@api.post('/all_product_info')
def get_all_product_info():
  filtered_products = {}
  for product_id, product in products.items():
    filtered_products[product_id] = {
      'id': product['id'],
      'name': product['name'],
      'price': product['price']
    }
  return json.dumps({'products': filtered_products})

"""
JSON schema for llms:
{
  "type": "object",
  "title": "GetProductInfoRequest",
  "description": "Get the product information and details by product id",
  "properties": {
    "product_id": {
      "type": "string",
      "description": "The id of the product to get the product information and details of"
    }
  },
  "required": ["product_id"]
}
"""
@api.post('/product_info')
def get_product_info():
  data = request.json
  product_id = data['product_id']
  if product_id not in products:
    return json.dumps({'error': f'Product with id{product_id} not found'}), 404
  product = products[product_id]
  return json.dumps({'product_id': product_id, 'product_name': product['name'], 'price': product['price']})


"""
JSON schema for llms:
{
  "type": "object",
  "title": "GetOrderStatusRequest",
  "description": "Get the order status of a product by product id",
  "properties": {
    "product_id": {
      "type": "string",
      "description": "The id of the product to get the order status of"
    }
  },
  "required": ["product_id"]
}
"""
@api.post('/order_status')
def get_order_status():
  data = request.json
  product_id = data['product_id']
  if product_id not in products:
    return json.dumps({'error': f'Product with id{product_id} not found'}), 404
  product = products[product_id]
  if 'ordered_on' not in product or not product['ordered_on']:
    return json.dumps({'product_id': product_id, 'product_name': product['name'], 'order_status': 'Order not placed yet'})
  return json.dumps({'product_id': product_id, 'product_name': product['name'], 'order_status': product['order_status']})

"""
JSON schema for llms:
{
  "type": "object",
  "title": "GetRefundStatusRequest",
  "description": "Get the refund status of a product by product id",
  "properties": {
    "product_id": {
      "type": "string",
      "description": "The id of the product to get the refund status of"
    }
  },
  "required": ["product_id"]
}
"""
@api.post('/refund_status')
def get_refund_status():
  data = request.json
  product_id = data['product_id']
  if product_id not in products:
    return json.dumps({'error': f'Product with id{product_id} not found'}), 404
  product = products[product_id]
  if 'ordered_on' not in product or not product['ordered_on']:
    return json.dumps({'product_id': product_id, 'product_name': product['name'], 'refund_initiated': False, 'refund_status': 'Order not placed yet'})
  if 'refund_initiated' not in product or not product['refund_initiated']:
    return json.dumps({'product_id': product_id, 'product_name': product['name'], 'refund_initiated': False, 'refund_status': 'Refund not initiated'})
  return json.dumps({'product_id': product_id, 'product_name': product['name'], 'refund_initiated': product['refund_initiated'], 'refund_status': product['refund_status']})

"""
JSON schema for llms:
{
  "type": "object",
  "title": "ProcessRefundRequest",
  "description": "Process the refund for a product by product id",
  "properties": {
    "product_id": {
      "type": "string",
      "description": "The id of the product to process the refund for"
    }
  },
  "required": ["product_id"]
}
"""
@api.post('/refund')
def process_refund():
  data = request.json
  product_id = data['product_id']
  if product_id not in products:
    return json.dumps({'error': f'Product with id{product_id} not found'}), 404
  product = products[product_id]
  if 'ordered_on' not in product or not product['ordered_on']:
    return json.dumps({'product_id': product_id, 'product_name': product['name'], 'refund_initiated': False, 'refund_status': 'Order not placed yet'})
  if 'refund_initiated' not in product or not product['refund_initiated']:
    product['refund_initiated'] = True
    product['refund_status'] = 'Refund process started. Might take 4-5 days to process.'
  return json.dumps({'product_id': product_id, 'product_name': product['name'], 'refund_initiated': product['refund_initiated'], 'refund_status': product['refund_status']})

def run_api():
  port = int(os.environ.get('ACTIONS_SERVER_PORT', '8989'))
  api.run(port=port)

if __name__ == '__main__':
  run_api()
