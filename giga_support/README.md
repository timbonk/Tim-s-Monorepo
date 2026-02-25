# Giga Support

Giga Support is a library designed to automate your support queries and continuously improve the AI as more support requests are processed.

### MVP Configuration

- Provide an API to ingest support requests and handle them in the backend.
- Provide another API to answer questions related to a specific project and return the answer to the user.

### Environment Variables

#### Database Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `POSTGRES_HOST` | `localhost` | PostgreSQL host |
| `POSTGRES_PORT` | `5432` | PostgreSQL port |
| `POSTGRES_USER` | `postgres` | PostgreSQL username |
| `POSTGRES_PASSWORD` | `postgres` | PostgreSQL password |
| `POSTGRES_DB` | `giga_support` | PostgreSQL database name |

#### Database Timeout Settings

These settings prevent long-running queries and lock waits from blocking the database:

| Variable | Default | Description |
|----------|---------|-------------|
| `DB_LOCK_TIMEOUT_MS` | `10000` (10s) | Max time (ms) to wait for acquiring a database lock. Queries waiting longer will fail with "lock timeout" error. |
| `DB_STATEMENT_TIMEOUT_MS` | `60000` (60s) | Max time (ms) for any query to run. Queries running longer will be cancelled. |
```

### Setting up Elasticsearch and to Test in local Elasticsearch

1. Create a Docker network for the Elasticsearch container:
   ```sh
   docker network create elastic-net
   ```

2. Start the Elasticsearch container with the following command:
   ```sh
   docker run -p 127.0.0.1:9200:9200 -d --name elasticsearch --network elastic-net \
     -e ELASTIC_PASSWORD=$ELASTIC_PASSWORD \
     -e "discovery.type=single-node" \
     -e "xpack.security.http.ssl.enabled=false" \
     -e "xpack.license.self_generated.type=trial" \
     docker.elastic.co/elasticsearch/elasticsearch:8.15.0
   ```

3. Verify the HTTP request:
   ```sh
   curl -X GET "http://127.0.0.1:9200"
   ```

### Configuration in `es_db.py`

Ensure your `INDEX_PREFIX` is set as follows in the `es_db.py` file:


### Migrating and Updating Elasticsearch Indices

To migrate and update the Elasticsearch indices, follow these steps:

1. **Create the `old-dev2-zepto-tickets` index**:
   ```sh
   PUT /old-dev2-zepto-tickets
   {
     "mappings": {
       "properties": {
         "created_time": {
           "type": "date"
         },
         "finished_time": {
           "type": "date"
         },
         "internal_comment": {
           "type": "object"
         },
         "pending_to_processing_time": {
           "type": "long"
         },
         "picked_up_by_agent_time": {
           "type": "date"
         },
         "reason": {
           "type": "text",
           "fielddata": true
         },
         "remark": {
           "type": "text",
           "fields": {
             "keyword": {
               "type": "keyword",
               "ignore_above": 256
             }
           }
         },
         "resolution_time": {
           "type": "long"
         },
         "status": {
           "type": "text",
           "fielddata": true
         },
         "support_agent_id": {
           "type": "text",
           "fields": {
             "keyword": {
               "type": "keyword",
               "ignore_above": 256
             }
           }
         },
         "ticket_id": {
           "type": "text",
           "fields": {
             "keyword": {
               "type": "keyword",
               "ignore_above": 256
             }
           }
         }
       }
     }
   }
   ```

2. **Transfer data from `dev-zepto-tickets` to `old-dev2-zepto-tickets`**:
   ```sh
   POST _reindex
   {
     "source": {
       "index": "dev-zepto-tickets"
     },
     "dest": {
       "index": "old-dev2-zepto-tickets"
     }
   }
   ```

3. **Create the `new-dev2-zepto-tickets` index**:
   ```sh
   PUT /new-dev2-zepto-tickets
   {
     "mappings": {
       "properties": {
         "created_time": {
           "type": "date"
         },
         "finished_time": {
           "type": "date"
         },
         "ticket_type": {
           "type": "text",
           "fielddata": true
         },
         "internal_comment": {
           "type": "object",
         },
         "pending_to_processing_time": {
           "type": "long"
         },
         "picked_up_by_agent_time": {
           "type": "date"
         },
         "reason": {
           "type": "text",
           "fielddata": true
         },
         "remark": {
           "type": "text",
           "fields": {
             "keyword": {
               "type": "keyword",
               "ignore_above": 256
             }
           }
         },
         "resolution_time": {
           "type": "long"
         },
         "status": {
           "type": "text",
           "fielddata": true
         },
         "support_agent_id": {
           "type": "text",
           "fields": {
             "keyword": {
               "type": "keyword",
               "ignore_above": 256
             }
           }
         },
         "ticket_id": {
           "type": "text",
           "fields": {
             "keyword": {
               "type": "keyword",
               "ignore_above": 256
             }
           }
         }
       }
     }
   }
   ```

4. **Transfer data from `old-dev2-zepto-tickets` to `new-dev2-zepto-tickets`**:
   ```sh
   POST _reindex
   {
     "source": {
       "index": "old-dev2-zepto-tickets"
     },
     "dest": {
       "index": "new-dev2-zepto-tickets"
     }
   }
   ```

5. **Run the update query to set the `ticket_type` field**:
   ```sh
   POST /new-dev2-zepto-tickets/_update_by_query
   {
     "script": {
       "source": """
         if (ctx._source.reason == 'not_wimo') {
           ctx._source.ticket_type = 'others';
         } else {
           ctx._source.ticket_type = 'where is my order';
         }
       """,
       "lang": "painless"
     },
     "query": {
       "match_all": {}
     }
   }
   ```

6. **Verify the new index mapping**:
   ```sh
   GET /new-dev2-zepto-tickets/_mapping
   ```

By following these steps, you will have successfully migrated and updated your Elasticsearch indices.
