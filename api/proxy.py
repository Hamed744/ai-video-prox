from flask import Flask, request, Response
import requests
import json

app = Flask(__name__)

# This is the Vercel entry point. 
# All requests to /api/proxy will be handled by this function.
@app.route('/api/proxy', defaults={'path': ''}, methods=['GET', 'POST', 'OPTIONS'])
@app.route('/api/proxy/<path:path>', methods=['GET', 'POST', 'OPTIONS'])
def proxy(path):
    # Handle CORS preflight requests
    if request.method == 'OPTIONS':
        headers = {
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type, X-HuggingFace-Space',
        }
        return ('', 204, headers)

    # Get the target Hugging Face space from the custom header sent by the frontend
    hf_space = request.headers.get('X-HuggingFace-Space')
    if not hf_space:
        return Response(
            json.dumps({'error': 'X-HuggingFace-Space header is missing'}),
            status=400,
            mimetype='application/json'
        )
    
    # Construct the full URL to the Hugging Face API endpoint
    target_url = f"https://{hf_space.replace('/', '-')}.hf.space/{path}"

    # Get the request body from the incoming request
    request_data = request.get_data()
    
    try:
        # Forward the request to Hugging Face, ensuring we stream the response.
        # This is crucial for Gradio's event stream protocol (Server-Sent Events).
        hf_response = requests.post(
            target_url,
            data=request_data,
            headers={'Content-Type': 'application/json'},
            stream=True
        )

        # The generator function to stream the response back to the client
        def generate():
            for chunk in hf_response.iter_content(chunk_size=1024):
                yield chunk
        
        # Create a Flask Response object that uses the generator
        # This streams the response from Hugging Face directly to the user's browser
        response = Response(generate(), status=hf_response.status_code)
        
        # Copy necessary headers from the Hugging Face response to our response
        # Most importantly, the 'content-type' for Server-Sent Events
        for key, value in hf_response.headers.items():
            if key.lower() in ['content-type', 'transfer-encoding', 'connection']:
                 response.headers[key] = value

        # Add CORS header to the final response to allow the browser to read it
        response.headers['Access-Control-Allow-Origin'] = '*'

        return response

    except requests.exceptions.RequestException as e:
        # Handle network errors or issues connecting to Hugging Face
        return Response(
            json.dumps({'error': f'Failed to connect to Hugging Face: {str(e)}'}),
            status=502, # Bad Gateway
            mimetype='application/json'
        )

# This part is for local testing and will not be used by Vercel
if __name__ == '__main__':
    app.run(debug=True)
