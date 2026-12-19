import requests
import argparse

def main():
    parser = argparse.ArgumentParser(description="Send image for watermarking.")
    parser.add_argument('--url', required=True, help="URL of the load balancer (e.g., http://localhost:8080/)")
    parser.add_argument('--image', default='result.jpg', help="Image file to send")
    parser.add_argument('--size', default='small', help="Watermark size (small, medium, large)")
    parser.add_argument('--output', default='output.jpg', help="Filename to save the watermarked image")
    
    args = parser.parse_args()

    with open(args.image, 'rb') as img_file:
        files = {'image': img_file}
        data = {'watermark-size': args.size}
        
        print(f"Sending image '{args.image}' to {args.url} with watermark size '{args.size}'...")
        response = requests.post(args.url, files=files, data=data)

        if response.status_code == 200:
            with open(args.output, 'wb') as out_file:
                out_file.write(response.content)
            print(f"✅ Output saved to: {args.output}")
        else:
            print(f"❌ Request failed with status code {response.status_code}: {response.text}")

if __name__ == '__main__':
    main()
