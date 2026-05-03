# Architecture Diagrams

## 1. Use Case Diagram

```plantuml
@startuml
left to right direction
actor User

rectangle "Smart Food Inventory System" {
  User --> (Register)
  User --> (Login)
  User --> (Logout)
  User --> (View Profile)
  User --> (Update Diet and Allergies)
  User --> (Add Product)
  User --> (Edit Product)
  User --> (Delete Product)
  User --> (List Products)
  User --> (View Expiring Products)
  User --> (Get Recipe Recommendations)
  User --> (View Dashboard)
}
@enduml
```

## 2. Sequence Diagram

```plantuml
@startuml
actor User
participant "React Frontend" as Frontend
participant "Django REST API" as API
database "PostgreSQL" as DB

User -> Frontend: Add product form
Frontend -> API: POST /products/
API -> DB: Save product with user id
DB --> API: Product saved
API --> Frontend: Product JSON
Frontend --> User: Updated inventory list

User -> Frontend: Request recommendations
Frontend -> API: GET /recipes/
API -> DB: Load user products
API -> DB: Find recipes with matching ingredients
DB --> API: Matching recipes
API --> Frontend: Recipe list
Frontend --> User: Show recommendations
@enduml
```

## 3. Class Diagram

```plantuml
@startuml
class User {
  id
  username
  email
  password
}

class UserProfile {
  id
  diet
  allergies
}

class Product {
  id
  name
  quantity
  unit
  expiration_date
  expiration_date_is_estimated
  expiration_note
  created_at
}

class Recipe {
  id
  title
  instructions
}

class Ingredient {
  id
  name
}

User "1" -- "1" UserProfile
User "1" -- "*" Product
Recipe "1" -- "*" Ingredient
@enduml
```

## 4. ER Diagram

```plantuml
@startuml
entity User {
  * id : integer
  --
  username : varchar
  email : varchar
  password : varchar
}

entity UserProfile {
  * id : integer
  --
  user_id : integer
  diet : varchar
  allergies : text
}

entity Product {
  * id : integer
  --
  user_id : integer
  name : varchar
  quantity : decimal
  unit : varchar
  expiration_date : date nullable
  expiration_date_is_estimated : boolean
  expiration_note : varchar
  created_at : datetime
}

entity Recipe {
  * id : integer
  --
  title : varchar
  instructions : text
}

entity Ingredient {
  * id : integer
  --
  recipe_id : integer
  name : varchar
}

User ||--|| UserProfile
User ||--o{ Product
Recipe ||--o{ Ingredient
@enduml
```
