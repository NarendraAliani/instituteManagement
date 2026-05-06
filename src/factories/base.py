import factory
from django.contrib.auth import get_user_model
from institutes.models import Institute
from students.models import Student
from academics.models import Course, Batch

User = get_user_model()

class InstituteFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Institute
    
    name = factory.Faker('company')
    subdomain = factory.LazyAttribute(lambda o: o.name.lower().replace(' ', '-'))
    email = factory.Faker('email')
    phone = '1234567890'

class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User
    
    username = factory.Faker('user_name')
    email = factory.Faker('email')
    institute = factory.SubFactory(InstituteFactory)

class StudentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Student
    
    first_name = factory.Faker('first_name')
    last_name = factory.Faker('last_name')
    institute = factory.SubFactory(InstituteFactory)
    enrollment_no = factory.Sequence(lambda n: f"ST-{n}")

class CourseFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Course
    
    name = factory.Faker('job')
    institute = factory.SubFactory(InstituteFactory)
    total_fees = 10000
