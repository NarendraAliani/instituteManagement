from django.views.generic import ListView
from django.shortcuts import redirect
from .models import Institute

class InstituteListView(ListView):
    model = Institute
    template_name = 'institutes.html'
    context_object_name = 'institutes'

    def post(self, request, *args, **kwargs):
        name = request.POST.get('name')
        subdomain = request.POST.get('subdomain')
        contact_email = request.POST.get('contact_email')
        contact_phone = request.POST.get('contact_phone')
        address = request.POST.get('address')
        
        logo = request.FILES.get('logo')
        signature = request.FILES.get('signature')
        
        Institute.objects.create(
            name=name,
            subdomain=subdomain,
            contact_email=contact_email,
            contact_phone=contact_phone,
            address=address,
            logo=logo,
            signature=signature
        )
        return redirect('institutes')

