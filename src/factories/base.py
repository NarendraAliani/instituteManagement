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
    contact_email = factory.Faker('email')
    contact_phone = '1234567890'


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"user_{n}")
    email = factory.Faker('email')
    institute = factory.SubFactory(InstituteFactory)
    role = 'INSTITUTE_ADMIN'


class CourseFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Course

    code = factory.Sequence(lambda n: f"CRS-{n}")
    name = factory.Faker('job')
    institute = factory.SubFactory(InstituteFactory)
    standard_fee = 10000


class StudentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Student

    first_name = factory.Faker('first_name')
    last_name = factory.Faker('last_name')
    whatsapp_number = factory.Sequence(lambda n: f"9{str(n).zfill(9)}")
    occupation = 'Student'
    institute = factory.SubFactory(InstituteFactory)
    enrollment_no = factory.Sequence(lambda n: f"ST-{n}")
