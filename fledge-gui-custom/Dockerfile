FROM docker.io/nginx:alpine

# Copy nginx configuration
COPY default.conf /etc/nginx/conf.d/default.conf

# Copy static HTML
COPY index.html /usr/share/nginx/html/index.html

# Set proper permissions
RUN chmod 644 /usr/share/nginx/html/index.html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
